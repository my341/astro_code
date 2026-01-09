import os
import cv2
import numpy as np
import random
from tqdm import tqdm
from pathlib import Path
import gc
import shutil
from photutils.detection import DAOStarFinder
from photutils.background import Background2D, MedianBackground


def detect_astronomical_objects(image):
    """
    使用photutils检测图像中的天文物体
    返回包含所有检测到物体的二值掩膜
    """
    if image.ndim == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    # 使用photutils的DAOStarFinder检测天体
    mean, median, std = np.mean(gray), np.median(gray), np.std(gray)
    # 设置参数：阈值2个像素，FWHM=3（连接面积约3个像素）
    daofind = DAOStarFinder(fwhm=3.0, threshold=2. * std)
    sources = daofind(gray - median)

    mask = np.zeros_like(gray, dtype=np.uint8)

    if sources is not None:
        for source in sources:
            x, y = int(source['xcentroid']), int(source['ycentroid'])
            # 在检测到的天体位置创建圆形掩膜
            cv2.circle(mask, (x, y), 10, 255, -1)

    return mask


def parse_yolo_label(label_path, img_width, img_height):
    """解析YOLO格式的标签文件"""
    annotations = []
    if os.path.exists(label_path):
        with open(label_path, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 5:
                    continue

                class_id = int(parts[0])
                # 转换归一化坐标到绝对坐标
                cx, cy, w, h = map(float, parts[1:5])
                x1 = int((cx - w / 2) * img_width)
                y1 = int((cy - h / 2) * img_height)
                x2 = int((cx + w / 2) * img_width)
                y2 = int((cy + h / 2) * img_height)

                # 确保坐标在图像范围内
                x1 = max(0, min(x1, img_width - 1))
                y1 = max(0, min(y1, img_height - 1))
                x2 = max(0, min(x2, img_width - 1))
                y2 = max(0, min(y2, img_height - 1))

                annotations.append({
                    'class_id': class_id,
                    'bbox': (x1, y1, x2, y2)
                })
    return annotations


def extract_objects_and_create_mask(image, annotations):
    """
    从图像中提取标注对象并创建掩膜
    返回标注的天体对象和未标注天体的掩膜
    """
    # 创建初始掩膜（全黑）
    annotated_mask = np.zeros(image.shape[:2], dtype=np.uint8)
    extracted_objects = []

    # 1. 添加标注的天体到掩膜并提取对象
    for ann in annotations:
        x1, y1, x2, y2 = ann['bbox']
        # 确保边界框有效
        if x1 >= x2 or y1 >= y2:
            continue

        # 计算边界框大小
        w = x2 - x1
        h = y2 - y1

        # 如果边界框太小，跳过
        if w < 2 or h < 2:
            continue

        # 提取对象图像
        obj_img = image[y1:y2, x1:x2].copy()

        # 如果对象图像无效，跳过
        if obj_img.size == 0:
            continue

        # 在掩膜上标记该区域为天体（矩形区域）
        cv2.rectangle(annotated_mask, (x1, y1), (x2, y2), 255, -1)

        extracted_objects.append({
            'class_id': ann['class_id'],
            'image': obj_img,
            'orig_bbox': (x1, y1, x2, y2)
        })

    # 2. 检测图像中的所有天体（包括已标注的）
    all_objects_mask = detect_astronomical_objects(image)

    # 3. 创建仅包含未标注天体的掩膜
    # 方法：从所有检测到的天体掩膜中减去已标注的区域
    # 使用形态学膨胀确保覆盖标注区域边缘
    kernel = np.ones((5, 5), np.uint8)
    expanded_annotated_mask = cv2.dilate(annotated_mask, kernel, iterations=1)
    unannotated_mask = cv2.subtract(all_objects_mask, expanded_annotated_mask)

    # 确保掩膜值为0或255
    unannotated_mask = np.clip(unannotated_mask, 0, 255).astype(np.uint8)

    return extracted_objects, unannotated_mask


def create_clean_background(image, unannotated_mask):
    """
    创建干净背景，仅移除未标注的天体区域
    保留标注的天体不变
    """
    # 使用photutils估计背景
    if image.ndim == 3:
        # 对于彩色图像，分别处理每个通道
        clean_bg = np.zeros_like(image)
        for c in range(image.shape[2]):
            channel = image[:, :, c].copy()

            # 使用photutils估计背景
            bkg_estimator = MedianBackground()
            bkg = Background2D(channel, (50, 50), filter_size=(3, 3),
                               bkg_estimator=bkg_estimator, exclude_percentile=90)

            # 创建通道的背景图像
            channel_bg = bkg.background

            # 应用掩膜：未标注天体区域使用估计的背景值
            clean_bg[:, :, c] = np.where(unannotated_mask > 0, channel_bg, channel)
    else:
        # 对于灰度图像
        # 使用photutils估计背景
        bkg_estimator = MedianBackground()
        bkg = Background2D(image, (50, 50), filter_size=(3, 3),
                           bkg_estimator=bkg_estimator, exclude_percentile=90)

        # 应用掩膜：未标注天体区域使用估计的背景值
        clean_bg = np.where(unannotated_mask > 0, bkg.background, image)

    return clean_bg.astype(image.dtype)


def process_dataset(input_path, output_path, dataset_types=['train', 'val', 'test']):
    """
    处理整个数据集，生成干净的背景图像并复制标签文件
    支持新的目录结构：images/train, images/val, images/test 和 labels/train, labels/val, labels/test
    """
    # 创建输出目录
    Path(output_path).mkdir(exist_ok=True, parents=True)

    # 收集所有图像文件
    image_exts = ['.jpg', '.jpeg', '.png', '.tiff', '.fits']

    # 处理每种数据集类型（train, val, test）
    for dataset_type in dataset_types:
        print(f"\n处理 {dataset_type} 数据集...")

        # 创建输出子目录
        output_images_dir = os.path.join(output_path, "images", dataset_type)
        output_labels_dir = os.path.join(output_path, "labels", dataset_type)
        Path(output_images_dir).mkdir(exist_ok=True, parents=True)
        Path(output_labels_dir).mkdir(exist_ok=True, parents=True)

        # 输入路径
        input_images_dir = os.path.join(input_path, "images", dataset_type)
        input_labels_dir = os.path.join(input_path, "labels", dataset_type)

        # 检查输入文件夹是否存在
        if not os.path.exists(input_images_dir):
            print(f"警告：图像文件夹不存在 - {input_images_dir}，跳过")
            continue
        if not os.path.exists(input_labels_dir):
            print(f"警告：标签文件夹不存在 - {input_labels_dir}，跳过")
            continue

        # 获取图像文件列表
        image_files = [f for f in os.listdir(input_images_dir)
                       if os.path.splitext(f)[1].lower() in image_exts]

        # 处理每个图像
        for img_file in tqdm(image_files, desc=f"处理 {dataset_type} 图像"):
            img_path = os.path.join(input_images_dir, img_file)
            img_name, img_ext = os.path.splitext(img_file)

            # 对应的标签文件路径
            label_path = os.path.join(input_labels_dir, f"{img_name}.txt")

            # 读取图像
            image = cv2.imread(img_path, cv2.IMREAD_UNCHANGED)
            if image is None:
                print(f"无法读取图像: {img_path}")
                continue

            # 转换为标准3通道或1通道
            if image.ndim == 2:
                image = image[..., np.newaxis]  # 增加通道维度
            elif image.shape[2] == 4:  # 移除alpha通道
                image = image[:, :, :3]
            elif image.shape[2] == 1:  # 复制为三通道
                image = np.repeat(image, 3, axis=2)

            img_height, img_width = image.shape[:2]

            # 解析标签
            annotations = parse_yolo_label(label_path, img_width, img_height)

            # 提取对象并创建未标注天体掩膜
            extracted_objects, unannotated_mask = extract_objects_and_create_mask(image, annotations)

            # 生成干净背景（只移除未标注天体）
            clean_bg = create_clean_background(image, unannotated_mask)

            # 保存修复后的背景
            bg_output_path = os.path.join(output_images_dir, f"{img_name}{img_ext}")
            cv2.imwrite(bg_output_path, clean_bg)

            # 复制标签文件（如果有）
            if os.path.exists(label_path):
                shutil.copy2(label_path, os.path.join(output_labels_dir, f"{img_name}.txt"))

            # 手动垃圾回收，释放内存
            del image, clean_bg, extracted_objects, unannotated_mask
            gc.collect()

        print(f"完成处理 {dataset_type} 数据集，保存到: {output_images_dir}")


if __name__ == "__main__":
    # 设置路径
    input_path = r"E:\yolo datases\crop_512\1"  # 包含images和labels子文件夹的路径
    output_path = r"E:\yolo datases\crop_512\clean_backgrounds"  # 输出文件夹

    # 确保输入路径存在
    if not os.path.exists(input_path):
        print(f"错误：输入路径不存在 - {input_path}")
    else:
        # 处理所有数据集类型
        process_dataset(
            input_path=input_path,
            output_path=output_path,
            dataset_types=['train', 'val', 'test']  # 处理所有三种数据集
        )
        print("处理完成！所有数据集已处理并复制到新位置。")