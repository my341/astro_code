import numpy as np
from astropy.wcs import WCS
from reproject import reproject_exact
import matplotlib.pyplot as plt
from astropy.coordinates import SkyCoord
import os
from PIL import Image
from scipy.ndimage import fourier_shift
from skimage.registration import phase_cross_correlation
from skimage.util import img_as_float


class ScaleAwareAligner:
    def __init__(self, gz_size=256, gzd_size=424, gz_scale=0.262, gzd_scale=0.262):
        self.base_sizes = {
            'gz': gz_size,
            'gzd': gzd_size
        }
        self.scales = {
            'gz': gz_scale / 3600,  # 转换为度/像素
            'gzd': gzd_scale / 3600
        }
        self.ref_wcs = None

    def _calculate_pixel_ratio(self):
        return self.scales['gz'] / self.scales['gzd']

    def create_adaptive_wcs(self, ra_center, dec_center):
        scale_ratio = self._calculate_pixel_ratio()
        # 根据各自的实际尺寸计算覆盖范围
        gz_coverage = self.base_sizes['gz'] * self.scales['gz']
        gzd_coverage = self.base_sizes['gzd'] * self.scales['gzd']
        target_coverage = min(gz_coverage, gzd_coverage)

        # 使用gzd的像素比例作为基准
        target_size = int(np.round(target_coverage / self.scales['gzd']))

        wcs = WCS(naxis=2)
        wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
        wcs.wcs.crpix = [target_size / 2 + 0.5, target_size / 2 + 0.5]
        wcs.wcs.crval = [ra_center, dec_center]
        wcs.wcs.cdelt = [-self.scales['gzd'], self.scales['gzd']]
        return wcs, (target_size, target_size)

    def align_images(self, gz_path, gzd_path, output_dir, ra_center, dec_center):
        gz_img = self._load_image(gz_path, 'gz')
        gzd_img = self._load_image(gzd_path, 'gzd')

        gz_wcs = self._create_source_wcs(ra_center, dec_center, 'gz')
        gzd_wcs = self._create_source_wcs(ra_center, dec_center, 'gzd')

        common_wcs, target_shape = self.create_adaptive_wcs(ra_center, dec_center)
        self.ref_wcs = common_wcs

        aligned_gz = self._reproject_image(gz_img, gz_wcs, common_wcs, target_shape)
        aligned_gzd = self._reproject_image(gzd_img, gzd_wcs, common_wcs, target_shape)

        # 新增配准步骤（修正位移方向）
        aligned_gzd, initial_shift = self._phase_register(aligned_gz, aligned_gzd)

        # 计算最终位移并测试对齐
        final_shift = self._calculate_shift(aligned_gz, aligned_gzd)
        shift_magnitude = np.linalg.norm(final_shift)
        threshold = 0.5  # 设置对齐阈值（像素）

        final_gz, final_gzd = self._optimized_crop(aligned_gz, aligned_gzd)

        # 打印对齐测试结果
        if shift_magnitude > threshold:
            print(f"✖ 图像未对齐！残留位移：{final_shift}，总位移量：{shift_magnitude:.2f}像素")
        else:
            print(f"✔ 图像已对齐，残留位移：{final_shift}，总位移量：{shift_magnitude:.2f}像素")

        self._save_results(final_gz, final_gzd, output_dir, ra_center, dec_center, final_shift)
        self._visualize(final_gz, final_gzd, final_shift)
        return final_gz, final_gzd

    def _calculate_shift(self, reference, target):
        """计算两幅图像之间的亚像素位移"""
        ref_norm = (reference - np.nanmean(reference)) / np.nanstd(reference)
        tgt_norm = (target - np.nanmean(target)) / np.nanstd(target)
        shift, error, diffphase = phase_cross_correlation(
            ref_norm, tgt_norm,
            upsample_factor=10,
            normalization='phase'
        )
        return shift

    def _phase_register(self, reference, target):
        """基于相位互相关的亚像素级配准（修正位移方向）"""
        # 预处理：标准化并转换为浮点型
        ref_norm = (reference - np.nanmean(reference)) / np.nanstd(reference)
        tgt_norm = (target - np.nanmean(target)) / np.nanstd(target)

        # 计算亚像素级平移量
        shift, error, diffphase = phase_cross_correlation(
            ref_norm, tgt_norm,
            upsample_factor=20,
            normalization='phase'
        )

        print(f"检测到初始位移: {shift}")

        # 检查位移量是否合理
        max_shift = 10  # 允许的最大位移量
        if np.any(np.abs(shift) > max_shift):
            print(f"警告：异常位移 {shift}，使用原始图像")
            return target, shift

        # 应用傅里叶平移（注意取反方向）
        registered = fourier_shift(np.fft.fftn(target), -shift)
        registered = np.fft.ifftn(registered).real

        # 应用窗函数减少边缘效应
        window = np.outer(np.hanning(registered.shape[0]), np.hanning(registered.shape[1]))
        registered *= window

        return registered, shift

    def _load_image(self, path, img_type):
        """根据图像类型验证尺寸"""
        img = np.array(Image.open(path).convert('L'), dtype=np.float32)
        expected_size = self.base_sizes[img_type]
        assert img.shape == (expected_size, expected_size), \
            f"{path} 尺寸错误，应为{expected_size}x{expected_size}，实际为{img.shape}"
        return img

    def _create_source_wcs(self, ra, dec, img_type):
        """根据图像类型创建对应的WCS"""
        base_size = self.base_sizes[img_type]
        wcs = WCS(naxis=2)
        wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
        # 中心像素坐标 (符合FITS标准)
        wcs.wcs.crpix = [base_size / 2 + 0.5, base_size / 2 + 0.5]
        wcs.wcs.crval = [ra, dec]
        # 注意坐标方向：
        # RA方向使用负值（向西递增）
        # DEC方向使用正值（向北递增）
        wcs.wcs.cdelt = [-self.scales[img_type], self.scales[img_type]]
        return wcs


    def _reproject_image(self, img, src_wcs, target_wcs, target_shape):
        aligned, _ = reproject_exact(
            (img, src_wcs),
            target_wcs.to_header(),
            shape_out=target_shape
        )
        return np.nan_to_num(aligned, nan=0.0)

    def _optimized_crop(self, img1, img2):
        """优化后的动态裁剪策略（保持不变）"""
        mask1 = img1 > np.percentile(img1, 5)
        mask2 = img2 > np.percentile(img2, 5)
        combined_mask = mask1 | mask2

        rows = np.any(combined_mask, axis=1)
        cols = np.any(combined_mask, axis=0)
        rmin, rmax = np.where(rows)[0][[0, -1]]
        cmin, cmax = np.where(cols)[0][[0, -1]]

        height = rmax - rmin
        width = cmax - cmin
        rmin = max(0, rmin - int(0.1 * height))
        rmax = min(img1.shape[0], rmax + int(0.1 * height))
        cmin = max(0, cmin - int(0.1 * width))
        cmax = min(img1.shape[1], cmax + int(0.1 * width))

        return img1[rmin:rmax, cmin:cmax], img2[rmin:rmax, cmin:cmax]

    def _save_results(self, gz, gzd, output_dir, ra, dec, shift):
        os.makedirs(output_dir, exist_ok=True)
        base = f"RA_{ra:.6f}_DEC_{dec:.6f}".replace('.', 'p')
        np.savez_compressed(
            os.path.join(output_dir, f"{base}_aligned.npz"),
            gz=gz, gzd=gzd, wcs_header=self.ref_wcs.to_header(), shift=shift
        )

    def _visualize(self, img1, img2, shift):
        plt.figure(figsize=(15, 6))

        vmin = min(np.percentile(img1, 2), np.percentile(img2, 2))
        vmax = max(np.percentile(img1, 98), np.percentile(img2, 98))

        plt.subplot(1, 3, 1)
        plt.imshow(img1, cmap='gray', vmin=vmin, vmax=vmax)
        plt.title(f'GZ图像\n尺寸: {img1.shape}')

        plt.subplot(1, 3, 2)
        plt.imshow(img2, cmap='gray', vmin=vmin, vmax=vmax)
        plt.title(f'GZD图像\n尺寸: {img2.shape}')

        plt.subplot(1, 3, 3)
        residual = img1 - img2
        plt.imshow(residual, cmap='coolwarm', vmin=-0.3 * vmax, vmax=0.3 * vmax)
        plt.title(f'残差图\n位移量: {shift}')
        plt.colorbar()

        plt.tight_layout()
        plt.show()


if __name__ == "__main__":
    aligner = ScaleAwareAligner(gz_size=256, gzd_size=424)
    aligner.align_images(
        gz_path=r"A:\decals\high_precision_matches\galaxy10\0226_ra165.200000_dec10.728000.png",
        gzd_path=r"A:\decals\high_precision_matches\decal\0226_ra165.200000_dec10.728000.png",
        output_dir="./aligned",
        ra_center=165.200000,
        dec_center=10.728000
    )