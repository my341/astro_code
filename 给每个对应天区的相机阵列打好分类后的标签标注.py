# import pandas as pd
# import numpy as np
#
# from astropy.io import fits
# from astropy.wcs import WCS
# import os
# import glob
# from matplotlib.patches import Rectangle
# from PIL import Image
# import matplotlib.pyplot as plt
# from matplotlib import font_manager
#
# # 设置中文字体
# plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
# plt.rcParams['axes.unicode_minus'] = False    # 用来正常显示负号
# # 配置路径
# csv_path = r"C:\Users\12977\Desktop\second_paper_fig\MyTable_2_myy.csv"
# fits_base_dir = r"A:\seecond_paper\FENGE_HOUXU\fenlei\fits"
# rgb_image_dir = r"A:\111\yolo_data\3805_TEST\3805_TEST_FIG"
# txt_output_dir = r"E:\yolo datases\3805__txt"
# figure_output_dir = r"E:\yolo datases\figure1"
#
# # 确保输出目录存在
# os.makedirs(txt_output_dir, exist_ok=True)
# os.makedirs(figure_output_dir, exist_ok=True)
#
# # 固定参数
# run_id = 3704
# camcol = 1
#
# # 天文参数配置
# pixel_scale = 0.396  # SDSS像素尺度(arcsec/pixel)
# min_box_size = 15  # 最小标注框(像素)
# max_box_size = 100  # 最大标注框(像素)
# psf_star_threshold = 0.9  # 恒星概率阈值
# class_id = 0  # 目标类别ID
# conf_threshold = 0.5  # 目标置信度阈值
# nms_threshold = 0.3  # NMS重叠阈值
#
# # 星等限制配置
# mag_threshold = 22  # 星等阈值（小于等于此值的目标将被保留）
# mag_band = 'r'  # 使用的波段（'u', 'g', 'r', 'i', 'z'）
#
#
# def calculate_box_size(row):
#     """动态计算标注框尺寸"""
#     # 恒星处理 - 使用固定小尺寸
#     if 'probPSF' in row and row['probPSF'] > psf_star_threshold:
#         return min_box_size
#
#     # 星系处理：使用Petrosian半径计算框大小
#     if 'petroR90_r' in row and not pd.isna(row['petroR90_r']):
#         # 将角秒转换为像素
#         r90_pixels = row['petroR90_r'] / pixel_scale
#         # 使用3倍R90作为框大小
#         box_size = r90_pixels * 3
#         # 限制在最小和最大值之间
#         return np.clip(box_size, min_box_size, max_box_size)
#
#     # 如果无法确定大小，使用默认中等尺寸
#     return 18
#
#
# def non_max_suppression(boxes, scores, threshold):
#     """
#     非极大值抑制(NMS)算法
#     :param boxes: 框列表 [x, y, w, h]
#     :param scores: 置信度分数列表
#     :param threshold: IoU阈值
#     :return: 保留的索引列表
#     """
#     if len(boxes) == 0:
#         return []
#
#     # 将框坐标转换为(x1, y1, x2, y2)格式
#     boxes = np.array(boxes)
#     x1 = boxes[:, 0] - boxes[:, 2] / 2
#     y1 = boxes[:, 1] - boxes[:, 3] / 2
#     x2 = boxes[:, 0] + boxes[:, 2] / 2
#     y2 = boxes[:, 1] + boxes[:, 3] / 2
#
#     # 计算每个框的面积
#     areas = (x2 - x1) * (y2 - y1)
#
#     # 按置信度分数降序排序
#     indices = np.argsort(scores)[::-1]
#
#     keep = []
#     while len(indices) > 0:
#         # 取当前最高分数的框
#         i = indices[0]
#         keep.append(i)
#
#         # 计算当前框与其他框的IoU
#         xx1 = np.maximum(x1[i], x1[indices[1:]])
#         yy1 = np.maximum(y1[i], y1[indices[1:]])
#         xx2 = np.minimum(x2[i], x2[indices[1:]])
#         yy2 = np.minimum(y2[i], y2[indices[1:]])
#
#         w = np.maximum(0.0, xx2 - xx1)
#         h = np.maximum(0.0, yy2 - yy1)
#         intersection = w * h
#
#         iou = intersection / (areas[i] + areas[indices[1:]] - intersection)
#
#         # 保留IoU小于阈值的框
#         idx = np.where(iou <= threshold)[0]
#         indices = indices[idx + 1]
#
#     return keep
#
#
# def process_field(rgb_image_path, df, run_id, camcol):
#     """处理单个场次的合成图像"""
#     # 从文件名提取field_id
#     filename = os.path.basename(rgb_image_path)
#
#     # 尝试匹配不同的文件名格式
#     if '_frame-irg-' in filename:
#         # 格式: _frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         field_id_str = parts[-1].split('.')[0]
#     elif 'frame-irg-' in filename:
#         # 格式: frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         field_id_str = parts[-1].split('.')[0]
#     else:
#         print(f"无法识别的文件名格式: {filename}")
#         return False
#
#     try:
#         field_id = int(field_id_str)
#     except ValueError:
#         print(f"无法从文件名 {filename} 中提取有效的field_id")
#         return False
#
#     print(f"\n{'=' * 80}")
#     print(f"处理场次 {field_id} (文件: {filename})")
#
#     # 构建三个波段的文件路径
#     band_files = {
#         'g': f"frame-g-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'r': f"frame-r-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'i': f"frame-i-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2"
#     }
#
#     # 1. 筛选当前场次的目标
#     try:
#         # 同时筛选指定场次和相机列
#         filtered_df = df[(df['field'] == field_id) & (df['camcol'] == camcol)]
#         print(f"场次 {field_id}, 相机列 {camcol} 的目标数量: {len(filtered_df)}")
#
#         # 如果没有找到匹配的目标
#         if len(filtered_df) == 0:
#             print(f"警告: 没有找到场次 {field_id} 相机列 {camcol} 的目标")
#             # 尝试仅按场次查找作为备用方案
#             filtered_df = df[df['field'] == field_id]
#             if len(filtered_df) > 0:
#                 print(f"找到场次 {field_id} 的目标 (无相机列过滤): {len(filtered_df)}")
#                 print(f"这些目标来自相机列: {filtered_df['camcol'].unique()}")
#             else:
#                 print(f"错误: 没有找到场次 {field_id} 的任何目标")
#                 return False
#
#         df_field = filtered_df
#
#         # 处理星等数据
#         mag_column = f'psfMag_{mag_band}'
#         if mag_column in df_field.columns:
#             # 计算星等分布（包括无效值）
#             mag_values = df_field[mag_column]
#             if len(mag_values) > 0:
#                 # 排除无效值计算统计信息
#                 valid_mag_values = mag_values[mag_values != -9999.0].dropna()
#                 if len(valid_mag_values) > 0:
#                     mag_min = valid_mag_values.min()
#                     mag_max = valid_mag_values.max()
#                     mag_mean = valid_mag_values.mean()
#                     print(f"{mag_band}波段星等范围: {mag_min:.2f} - {mag_max:.2f}, 平均值: {mag_mean:.2f}")
#                 else:
#                     print(f"警告: 没有有效的星等值")
#
#                 # 统计无效星等目标数量
#                 invalid_count = (df_field[mag_column] == -9999.0).sum()
#                 print(f"无效星等值数量: {invalid_count}")
#
#             # 过滤目标：保留星等值≤mag_threshold的目标，以及星等值为-9999.0的目标
#             targets = df_field[(df_field[mag_column] <= mag_threshold) | (df_field[mag_column] == -9999.0)].copy()
#             print(f"应用星等限制: ≤{mag_threshold}或无效值 (保留目标: {len(targets)}/{len(df_field)})")
#         else:
#             targets = df_field.copy()
#             print(f"警告: 数据中不存在列 {mag_column}，使用所有目标")
#
#         # 计算动态框大小
#         targets['box_size'] = targets.apply(calculate_box_size, axis=1)
#
#         # 保存目标信息
#         targets = targets[['ra', 'dec', 'box_size', 'probPSF', 'petroR90_r', mag_column]]
#         # 如果有其他波段星等信息，也保留
#         for band in ['u', 'g', 'r', 'i', 'z']:
#             col_name = f'psfMag_{band}'
#             if col_name in df_field.columns and col_name != mag_column:
#                 targets[col_name] = df_field[col_name]
#
#         print(f"最终有效目标数量: {len(targets)}")
#         print(
#             f"框大小统计: 最小值={targets['box_size'].min():.1f}, 最大值={targets['box_size'].max():.1f}, 平均值={targets['box_size'].mean():.1f}")
#
#     except Exception as e:
#         print(f"目标筛选失败: {str(e)}")
#         return False
#
#     # 2. 获取r波段的WCS信息
#     r_band_path = os.path.join(fits_base_dir, band_files['r'])
#
#     if not os.path.exists(r_band_path):
#         print(f"警告: r波段文件不存在: {r_band_path}")
#         return False
#
#     try:
#         with fits.open(r_band_path) as hdul:
#             # 存储WCS
#             wcs_r = WCS(hdul[0].header)
#             r_data = hdul[0].data.astype(np.float32)
#             r_height, r_width = r_data.shape
#             print(f"r波段图像尺寸: {r_width}x{r_height}")
#     except Exception as e:
#         print(f"读取r波段FITS文件失败: {str(e)}")
#         return False
#
#     # 3. 处理合成图像
#     try:
#         # 读取合成图像
#         rgb_image = plt.imread(rgb_image_path)
#         rgb_height, rgb_width, _ = rgb_image.shape
#         print(f"合成图像尺寸: {rgb_width}x{rgb_height}")
#
#         # 创建输出图像
#         plt.figure(figsize=(15, 10))
#         ax = plt.subplot()
#
#         # 显示合成图像（原点在左上角）
#         plt.imshow(rgb_image, origin='upper')
#         plt.gca().invert_yaxis()  # 反转Y轴以匹配天文坐标
#
#         # 准备NMS输入数据
#         boxes = []
#         scores = []
#         valid_targets = []
#
#         # 添加验证统计信息
#         conversion_stats = {
#             'total_targets': len(targets),
#             'out_of_bounds': 0,
#             'invalid_coords': 0,
#             'in_image': 0
#         }
#
#         # 收集所有有效目标（使用r波段的WCS）
#         for _, row in targets.iterrows():
#             try:
#                 pix_coords = wcs_r.wcs_world2pix([[row['ra'], row['dec']]], 0)[0]
#                 x, y = pix_coords
#
#                 # 验证坐标有效性
#                 if not np.isfinite(x) or not np.isfinite(y):
#                     conversion_stats['invalid_coords'] += 1
#                     continue
#
#                 box_size = row['box_size']
#
#                 # 调整Y坐标以匹配图像坐标系（原点在左上角）
#                 y_img = rgb_height - y  # 将FITS坐标转换为图像坐标
#
#                 # 检查目标是否在图像范围内
#                 if 0 <= x < rgb_width and 0 <= y_img < rgb_height:
#                     # 计算置信度（使用恒星概率或固定值）
#                     if 'probPSF' in row and not pd.isna(row['probPSF']):
#                         score = row['probPSF']  # 恒星使用probPSF
#                     else:
#                         score = 0.8  # 星系使用固定置信度
#
#                     # 使用调整后的坐标
#                     boxes.append([x, y_img, box_size, box_size])
#                     scores.append(score)
#                     valid_targets.append(row)
#                     conversion_stats['in_image'] += 1
#                 else:
#                     conversion_stats['out_of_bounds'] += 1
#
#             except Exception as e:
#                 print(f"坐标转换错误: {str(e)}")
#                 conversion_stats['invalid_coords'] += 1
#
#         # 输出验证统计信息
#         print("\n=== 坐标转换验证 ===")
#         print(f"总目标数: {conversion_stats['total_targets']}")
#         print(f"成功转换坐标: {conversion_stats['in_image'] + conversion_stats['out_of_bounds']}")
#         print(f"无效坐标: {conversion_stats['invalid_coords']}")
#         print(f"图像内目标: {conversion_stats['in_image']}")
#         print(f"图像外目标: {conversion_stats['out_of_bounds']}")
#
#         # 应用非极大值抑制
#         if len(boxes) > 0:
#             keep_indices = non_max_suppression(boxes, scores, nms_threshold)
#             print(f"合成图像应用NMS后保留目标: {len(keep_indices)}/{len(boxes)}")
#
#             # 生成YOLO标注文件
#             txt_filename = os.path.basename(rgb_image_path).replace('.jpg', '.txt')
#             txt_output_path = os.path.join(txt_output_dir, txt_filename)
#
#             with open(txt_output_path, 'w') as f:
#                 for idx in keep_indices:
#                     row = valid_targets[idx]
#                     x, y_img, box_size, _ = boxes[idx]
#
#                     # 转换为YOLO格式（归一化坐标）
#                     x_center = x / rgb_width
#                     y_center = y_img / rgb_height
#                     box_w = box_size / rgb_width
#                     box_h = box_size / rgb_height
#
#                     f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {box_w:.6f} {box_h:.6f}\n")
#
#             print(f"已生成YOLO标注文件: {txt_output_path}")
#
#             # 绘制保留的框
#             for idx in keep_indices:
#                 row = valid_targets[idx]
#                 x, y_img, box_size, _ = boxes[idx]  # 使用转换后的y坐标
#
#                 # 确保框不会超出图像边界
#                 x_min = max(0, x - box_size / 2)
#                 y_min = max(0, y_img - box_size / 2)
#                 actual_size = min(box_size, rgb_width - x_min, rgb_height - y_min)
#
#                 # 根据目标类型设置颜色
#                 if 'probPSF' in row and row['probPSF'] > psf_star_threshold:
#                     color = 'red'  # 恒星 - 红色
#                 else:
#                     color = 'red'  # 星系 - 青色
#
#                 rect = Rectangle((x_min, y_min), actual_size, actual_size,
#                                  linewidth=1.5, edgecolor=color, facecolor='none', alpha=0.7)
#                 ax.add_patch(rect)
#
#             # 在图像上添加标注计数器
#             plt.figtext(0.02, 0.95, f"标注目标数: {len(keep_indices)}/{len(valid_targets)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#             plt.figtext(0.02, 0.92, f"总目标数: {len(targets)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#             plt.figtext(0.02, 0.89, f"NMS移除: {len(boxes) - len(keep_indices)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#         else:
#             print("警告: 没有有效的目标框需要绘制")
#
#         # 设置标题和保存图像
#         plt.xlabel('X (pixels)')
#         plt.ylabel('Y (pixels)')
#         plt.title(f'场次 {field_id} - 检测到的天体 ({len(keep_indices) if "keep_indices" in locals() else 0} 个)')
#
#         # 保存带标注的图像
#         output_img_path = os.path.join(figure_output_dir, f"annotated_{os.path.basename(rgb_image_path)}")
#         plt.savefig(output_img_path, dpi=150, bbox_inches='tight')
#         print(f"已保存带标注框的图像: {output_img_path}")
#         plt.close()
#
#         return True
#
#     except Exception as e:
#         print(f"处理合成图像失败: {str(e)}")
#         return False
#
#
# def main():
#     """主函数"""
#     # 读取CSV数据
#     try:
#         df = pd.read_csv(csv_path)
#         print(f"成功加载CSV数据，总记录数: {len(df)}")
#     except Exception as e:
#         print(f"CSV读取失败: {str(e)}")
#         return
#
#     # 获取所有合成图像路径
#     rgb_images = glob.glob(os.path.join(rgb_image_dir, '*.jpg'))
#     print(f"找到 {len(rgb_images)} 个合成图像文件")
#
#     if not rgb_images:
#         print("错误: 没有找到任何合成图像文件")
#         return
#
#     # 处理每个合成图像
#     success_count = 0
#     failure_count = 0
#     skipped_count = 0
#
#     for i, image_path in enumerate(rgb_images):
#         print(f"\n\n处理图像 {i + 1}/{len(rgb_images)}: {os.path.basename(image_path)}")
#
#         # 处理当前图像
#         result = process_field(image_path, df, run_id, camcol)
#
#         if result:
#             success_count += 1
#         else:
#             failure_count += 1
#             # 如果处理失败，记录日志
#             print(f"处理失败: {os.path.basename(image_path)}")
#
#     # 输出处理结果统计
#     print("\n" + "=" * 80)
#     print("处理结果汇总:")
#     print(f"成功处理的图像: {success_count}")
#     print(f"处理失败的图像: {failure_count}")
#     print(f"跳过的图像: {skipped_count}")
#     print(f"总计处理的图像: {len(rgb_images)}")
#     print("=" * 80)
#
#
# if __name__ == "__main__":
#     main()
#
#
#
#
# import pandas as pd
# import numpy as np
# from astropy.io import fits
# from astropy.wcs import WCS
# import os
# import glob
# from matplotlib.patches import Rectangle
# from PIL import Image
# import matplotlib.pyplot as plt
# from matplotlib import font_manager
#
# # 设置中文字体
# plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
# plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号
#
# # 固定参数
# run_id = 3805
#
# # 天文参数配置
# pixel_scale = 0.396  # SDSS像素尺度(arcsec/pixel)
# min_box_size = 15  # 最小标注框(像素)
# max_box_size = 100  # 最大标注框(像素)
# psf_star_threshold = 0.9  # 恒星概率阈值
# class_id = 0  # 目标类别ID
# conf_threshold = 0.5  # 目标置信度阈值
# nms_threshold = 0.3  # NMS重叠阈值
#
# # 星等限制配置
# mag_threshold = 22  # 星等阈值（小于等于此值的目标将被保留）
# mag_band = 'r'  # 使用的波段（'u', 'g', 'r', 'i', 'z'）
#
# # 类别映射字典
# class_mapping = {
#     'STAR': 0,
#     'GALAXY': 1,
#     'QSO': 2
# }
#
#
# def calculate_box_size(row):
#     """动态计算标注框尺寸"""
#     # 恒星处理 - 使用固定小尺寸
#     if 'probPSF' in row and row['probPSF'] > psf_star_threshold:
#         return min_box_size
#
#     # 星系处理：使用Petrosian半径计算框大小
#     if 'petroR90_r' in row and not pd.isna(row['petroR90_r']):
#         # 将角秒转换为像素
#         r90_pixels = row['petroR90_r'] / pixel_scale
#         # 使用3倍R90作为框大小
#         box_size = r90_pixels * 3
#         # 限制在最小和最大值之间
#         return np.clip(box_size, min_box_size, max_box_size)
#
#     # 如果无法确定大小，使用默认中等尺寸
#     return 18
#
#
# def non_max_suppression(boxes, scores, threshold):
#     """
#     非极大值抑制(NMS)算法
#     :param boxes: 框列表 [x, y, w, h]
#     :param scores: 置信度分数列表
#     :param threshold: IoU阈值
#     :return: 保留的索引列表
#     """
#     if len(boxes) == 0:
#         return []
#
#     # 将框坐标转换为(x1, y1, x2, y2)格式
#     boxes = np.array(boxes)
#     x1 = boxes[:, 0] - boxes[:, 2] / 2
#     y1 = boxes[:, 1] - boxes[:, 3] / 2
#     x2 = boxes[:, 0] + boxes[:, 2] / 2
#     y2 = boxes[:, 1] + boxes[:, 3] / 2
#
#     # 计算每个框的面积
#     areas = (x2 - x1) * (y2 - y1)
#
#     # 按置信度分数降序排序
#     indices = np.argsort(scores)[::-1]
#
#     keep = []
#     while len(indices) > 0:
#         # 取当前最高分数的框
#         i = indices[0]
#         keep.append(i)
#
#         # 计算当前框与其他框的IoU
#         xx1 = np.maximum(x1[i], x1[indices[1:]])
#         yy1 = np.maximum(y1[i], y1[indices[1:]])
#         xx2 = np.minimum(x2[i], x2[indices[1:]])
#         yy2 = np.minimum(y2[i], y2[indices[1:]])
#
#         w = np.maximum(0.0, xx2 - xx1)
#         h = np.maximum(0.0, yy2 - yy1)
#         intersection = w * h
#
#         iou = intersection / (areas[i] + areas[indices[1:]] - intersection)
#
#         # 保留IoU小于阈值的框
#         idx = np.where(iou <= threshold)[0]
#         indices = indices[idx + 1]
#
#     return keep
#
#
# def process_field(rgb_image_path, df, run_id, camcol, fits_base_dir, txt_output_dir, figure_output_dir):
#     """处理单个场次的合成图像"""
#     # 从文件名提取field_id
#     filename = os.path.basename(rgb_image_path)
#
#     # 尝试匹配不同的文件名格式
#     if '_frame-irg-' in filename:
#         # 格式: _frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         field_id_str = parts[-1].split('.')[0]
#     elif 'frame-irg-' in filename:
#         # 格式: frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         field_id_str = parts[-1].split('.')[0]
#     else:
#         print(f"无法识别的文件名格式: {filename}")
#         return False
#
#     try:
#         field_id = int(field_id_str)
#     except ValueError:
#         print(f"无法从文件名 {filename} 中提取有效的field_id")
#         return False
#
#     print(f"\n{'=' * 80}")
#     print(f"处理场次 {field_id} (相机列: {camcol}, 文件: {filename})")
#
#     # 构建三个波段的文件路径
#     band_files = {
#         'g': f"frame-g-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'r': f"frame-r-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'i': f"frame-i-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2"
#     }
#
#     # 1. 筛选当前场次的目标
#     try:
#         # 同时筛选指定场次和相机列
#         filtered_df = df[(df['field'] == field_id) & (df['camcol'] == camcol)]
#         print(f"场次 {field_id}, 相机列 {camcol} 的目标数量: {len(filtered_df)}")
#
#         # 如果没有找到匹配的目标
#         if len(filtered_df) == 0:
#             print(f"警告: 没有找到场次 {field_id} 相机列 {camcol} 的目标")
#             # 尝试仅按场次查找作为备用方案
#             filtered_df = df[df['field'] == field_id]
#             if len(filtered_df) > 0:
#                 print(f"找到场次 {field_id} 的目标 (无相机列过滤): {len(filtered_df)}")
#                 print(f"这些目标来自相机列: {filtered_df['camcol'].unique()}")
#             else:
#                 print(f"错误: 没有找到场次 {field_id} 的任何目标")
#                 return False
#
#         df_field = filtered_df
#
#         # 处理星等数据
#         mag_column = f'psfMag_{mag_band}'
#         if mag_column in df_field.columns:
#             # 计算星等分布（包括无效值）
#             mag_values = df_field[mag_column]
#             if len(mag_values) > 0:
#                 # 排除无效值计算统计信息
#                 valid_mag_values = mag_values[mag_values != -9999.0].dropna()
#                 if len(valid_mag_values) > 0:
#                     mag_min = valid_mag_values.min()
#                     mag_max = valid_mag_values.max()
#                     mag_mean = valid_mag_values.mean()
#                     print(f"{mag_band}波段星等范围: {mag_min:.2f} - {mag_max:.2f}, 平均值: {mag_mean:.2f}")
#                 else:
#                     print(f"警告: 没有有效的星等值")
#
#                 # 统计无效星等目标数量
#                 invalid_count = (df_field[mag_column] == -9999.0).sum()
#                 print(f"无效星等值数量: {invalid_count}")
#
#             # 过滤目标：保留星等值≤mag_threshold的目标，以及星等值为-9999.0的目标
#             targets = df_field[(df_field[mag_column] <= mag_threshold) | (df_field[mag_column] == -9999.0)].copy()
#             print(f"应用星等限制: ≤{mag_threshold}或无效值 (保留目标: {len(targets)}/{len(df_field)})")
#         else:
#             targets = df_field.copy()
#             print(f"警告: 数据中不存在列 {mag_column}，使用所有目标")
#
#         # 计算动态框大小
#         targets['box_size'] = targets.apply(calculate_box_size, axis=1)
#
#         # 保存目标信息
#         targets = targets[['ra', 'dec', 'box_size', 'probPSF', 'petroR90_r', mag_column, 'spec_class']]
#         # 如果有其他波段星等信息，也保留
#         for band in ['u', 'g', 'r', 'i', 'z']:
#             col_name = f'psfMag_{band}'
#             if col_name in df_field.columns and col_name != mag_column:
#                 targets[col_name] = df_field[col_name]
#
#         print(f"最终有效目标数量: {len(targets)}")
#         print(
#             f"框大小统计: 最小值={targets['box_size'].min():.1f}, 最大值={targets['box_size'].max():.1f}, 平均值={targets['box_size'].mean():.1f}")
#
#     except Exception as e:
#         print(f"目标筛选失败: {str(e)}")
#         return False
#
#     # 2. 获取r波段的WCS信息
#     r_band_path = os.path.join(fits_base_dir, band_files['r'])
#
#     if not os.path.exists(r_band_path):
#         print(f"警告: r波段文件不存在: {r_band_path}")
#         return False
#
#     try:
#         with fits.open(r_band_path) as hdul:
#             # 存储WCS
#             wcs_r = WCS(hdul[0].header)
#             r_data = hdul[0].data.astype(np.float32)
#             r_height, r_width = r_data.shape
#             print(f"r波段图像尺寸: {r_width}x{r_height}")
#     except Exception as e:
#         print(f"读取r波段FITS文件失败: {str(e)}")
#         return False
#
#     # 3. 处理合成图像
#     try:
#         # 读取合成图像
#         rgb_image = plt.imread(rgb_image_path)
#         rgb_height, rgb_width, _ = rgb_image.shape
#         print(f"合成图像尺寸: {rgb_width}x{rgb_height}")
#
#         # 创建输出图像
#         plt.figure(figsize=(15, 10))
#         ax = plt.subplot()
#
#         # 显示合成图像（原点在左上角）
#         plt.imshow(rgb_image, origin='upper')
#         plt.gca().invert_yaxis()  # 反转Y轴以匹配天文坐标
#
#         # 准备NMS输入数据
#         boxes = []
#         scores = []
#         valid_targets = []
#         class_ids = []
#
#         # 添加验证统计信息
#         conversion_stats = {
#             'total_targets': len(targets),
#             'out_of_bounds': 0,
#             'invalid_coords': 0,
#             'in_image': 0
#         }
#
#         # 收集所有有效目标（使用r波段的WCS）
#         for _, row in targets.iterrows():
#             try:
#                 pix_coords = wcs_r.wcs_world2pix([[row['ra'], row['dec']]], 0)[0]
#                 x, y = pix_coords
#
#                 # 验证坐标有效性
#                 if not np.isfinite(x) or not np.isfinite(y):
#                     conversion_stats['invalid_coords'] += 1
#                     continue
#
#                 box_size = row['box_size']
#
#                 # 调整Y坐标以匹配图像坐标系（原点在左上角）
#                 y_img = rgb_height - y  # 将FITS坐标转换为图像坐标
#
#                 # 检查目标是否在图像范围内
#                 if 0 <= x < rgb_width and 0 <= y_img < rgb_height:
#                     # 计算置信度（使用恒星概率或固定值）
#                     if 'probPSF' in row and not pd.isna(row['probPSF']):
#                         score = row['probPSF']  # 恒星使用probPSF
#                     else:
#                         score = 0.8  # 星系使用固定置信度
#
#                     # 获取类别ID
#                     spec_class = row['spec_class'].strip().upper()
#                     class_id_val = class_mapping.get(spec_class, 0)  # 默认为0 (恒星)
#
#                     # 使用调整后的坐标
#                     boxes.append([x, y_img, box_size, box_size])
#                     scores.append(score)
#                     valid_targets.append(row)
#                     class_ids.append(class_id_val)
#                     conversion_stats['in_image'] += 1
#                 else:
#                     conversion_stats['out_of_bounds'] += 1
#
#             except Exception as e:
#                 print(f"坐标转换错误: {str(e)}")
#                 conversion_stats['invalid_coords'] += 1
#
#         # 输出验证统计信息
#         print("\n=== 坐标转换验证 ===")
#         print(f"总目标数: {conversion_stats['total_targets']}")
#         print(f"成功转换坐标: {conversion_stats['in_image'] + conversion_stats['out_of_bounds']}")
#         print(f"无效坐标: {conversion_stats['invalid_coords']}")
#         print(f"图像内目标: {conversion_stats['in_image']}")
#         print(f"图像外目标: {conversion_stats['out_of_bounds']}")
#
#         # 应用非极大值抑制
#         if len(boxes) > 0:
#             keep_indices = non_max_suppression(boxes, scores, nms_threshold)
#             print(f"合成图像应用NMS后保留目标: {len(keep_indices)}/{len(boxes)}")
#
#             # 生成YOLO标注文件
#             txt_filename = os.path.basename(rgb_image_path).replace('.jpg', '.txt')
#             txt_output_path = os.path.join(txt_output_dir, txt_filename)
#
#             with open(txt_output_path, 'w') as f:
#                 for idx in keep_indices:
#                     row = valid_targets[idx]
#                     x, y_img, box_size, _ = boxes[idx]
#
#                     # 转换为YOLO格式（归一化坐标）
#                     x_center = x / rgb_width
#                     y_center = y_img / rgb_height
#                     box_w = box_size / rgb_width
#                     box_h = box_size / rgb_height
#
#                     # 获取类别ID
#                     class_id_val = class_ids[idx]
#
#                     f.write(f"{class_id_val} {x_center:.6f} {y_center:.6f} {box_w:.6f} {box_h:.6f}\n")
#
#             print(f"已生成YOLO标注文件: {txt_output_path}")
#
#             # 绘制保留的框
#             color_map = {0: 'red', 1: 'cyan', 2: 'yellow'}  # 恒星:红, 星系:青, 类星体:黄
#             class_names = {0: '恒星', 1: '星系', 2: '类星体'}
#
#             for idx in keep_indices:
#                 row = valid_targets[idx]
#                 x, y_img, box_size, _ = boxes[idx]  # 使用转换后的y坐标
#                 class_id_val = class_ids[idx]
#
#                 # 确保框不会超出图像边界
#                 x_min = max(0, x - box_size / 2)
#                 y_min = max(0, y_img - box_size / 2)
#                 actual_size = min(box_size, rgb_width - x_min, rgb_height - y_min)
#
#                 # 根据目标类型设置颜色
#                 color = color_map.get(class_id_val, 'white')  # 默认为白色
#
#                 rect = Rectangle((x_min, y_min), actual_size, actual_size,
#                                  linewidth=1.5, edgecolor=color, facecolor='none', alpha=0.7)
#                 ax.add_patch(rect)
#
#                 # 添加类别标签
#                 plt.text(x_min + 5, y_min + 15, class_names[class_id_val],
#                          color=color, fontsize=9, weight='bold')
#
#             # 在图像上添加标注计数器
#             plt.figtext(0.02, 0.95, f"标注目标数: {len(keep_indices)}/{len(valid_targets)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#             plt.figtext(0.02, 0.92, f"总目标数: {len(targets)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#             plt.figtext(0.02, 0.89, f"NMS移除: {len(boxes) - len(keep_indices)}",
#                         fontsize=12, color='white', backgroundcolor='black')
#         else:
#             print("警告: 没有有效的目标框需要绘制")
#
#         # 设置标题和保存图像
#         plt.xlabel('X (pixels)')
#         plt.ylabel('Y (pixels)')
#         plt.title(
#             f'场次 {field_id} - 相机列 {camcol} - 检测到的天体 ({len(keep_indices) if "keep_indices" in locals() else 0} 个)')
#
#         # 保存带标注的图像
#         output_img_path = os.path.join(figure_output_dir, f"annotated_{os.path.basename(rgb_image_path)}")
#         plt.savefig(output_img_path, dpi=150, bbox_inches='tight')
#         print(f"已保存带标注框的图像: {output_img_path}")
#         plt.close()
#
#         return True
#
#     except Exception as e:
#         print(f"处理合成图像失败: {str(e)}")
#         return False
#
#
# def main():
#     """主函数"""
#     # 读取CSV数据
#     csv_path = r"E:\yolo datases\MyTable_4_myy_1.csv"
#     try:
#         df = pd.read_csv(csv_path)
#         print(f"成功加载CSV数据，总记录数: {len(df)}")
#
#         # 确保spec_class列存在
#         if 'spec_class' not in df.columns:
#             print("错误: CSV文件中缺少'spec_class'列")
#             return
#     except Exception as e:
#         print(f"CSV读取失败: {str(e)}")
#         return
#
#     # 处理所有相机列 (1-5)
#     camcols = [1,2,3,4,5,6 ]
#
#     # 存储处理统计信息
#     global_stats = {
#         'total_images': 0,
#         'success_images': 0,
#         'failure_images': 0
#     }
#
#     for camcol in camcols:
#         print(f"\n{'#' * 80}")
#         print(f"开始处理相机列 {camcol}")
#         print(f"{'#' * 80}")
#
#         # 配置路径 (每个相机列不同)
#         fits_base_dir = f"E:\\yolo datases\\3805_{camcol}_fits"
#         rgb_image_dir = f"E:\\yolo datases\\3805_{camcol}_fig"
#         txt_output_dir = f"A:\\111\\yolo_data\\3805\\3805_camol{camcol}_txt"
#         figure_output_dir = f"A:\\111\\yolo_data\\3805\\figure{camcol}"
#
#         # 确保输出目录存在
#         os.makedirs(txt_output_dir, exist_ok=True)
#         os.makedirs(figure_output_dir, exist_ok=True)
#
#         print(f"FITS文件目录: {fits_base_dir}")
#         print(f"合成图像目录: {rgb_image_dir}")
#         print(f"标注文件输出目录: {txt_output_dir}")
#         print(f"带标注图像输出目录: {figure_output_dir}")
#
#         # 获取所有合成图像路径
#         rgb_images = glob.glob(os.path.join(rgb_image_dir, '*.jpg'))
#         print(f"找到 {len(rgb_images)} 个合成图像文件")
#
#         if not rgb_images:
#             print(f"警告: 相机列 {camcol} 没有找到任何合成图像文件")
#             continue
#
#         # 处理每个合成图像
#         success_count = 0
#         failure_count = 0
#
#         for i, image_path in enumerate(rgb_images):
#             print(f"\n\n处理图像 {i + 1}/{len(rgb_images)}: {os.path.basename(image_path)}")
#
#             # 处理当前图像
#             result = process_field(
#                 image_path,
#                 df,
#                 run_id,
#                 camcol,
#                 fits_base_dir,
#                 txt_output_dir,
#                 figure_output_dir
#             )
#
#             if result:
#                 success_count += 1
#             else:
#                 failure_count += 1
#                 print(f"处理失败: {os.path.basename(image_path)}")
#
#         # 更新全局统计
#         global_stats['total_images'] += len(rgb_images)
#         global_stats['success_images'] += success_count
#         global_stats['failure_images'] += failure_count
#
#         # 输出当前相机列处理结果
#         print(f"\n{'=' * 80}")
#         print(f"相机列 {camcol} 处理结果:")
#         print(f"成功处理的图像: {success_count}")
#         print(f"处理失败的图像: {failure_count}")
#         print(f"总计处理的图像: {len(rgb_images)}")
#         print("=" * 80)
#
#     # 输出全局处理结果统计
#     print("\n" + "=" * 80)
#     print("全局处理结果汇总:")
#     print(f"总处理的图像: {global_stats['total_images']}")
#     print(f"成功处理的图像: {global_stats['success_images']}")
#     print(f"处理失败的图像: {global_stats['failure_images']}")
#     print(f"成功率: {global_stats['success_images'] / global_stats['total_images'] * 100:.1f}%")
#     print("=" * 80)
#
#
# if __name__ == "__main__":
#     main()
# import pandas as pd
# import numpy as np
#
# from astropy.io import fits
# from astropy.wcs import WCS
# import os
# import glob
# from PIL import Image
# import matplotlib.pyplot as plt
# from matplotlib import font_manager
#
# # 设置中文字体
# plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
# plt.rcParams['axes.unicode_minus'] = False    # 用来正常显示负号
# # 配置路径
# csv_path = r"C:\Users\12977\Desktop\second_paper_fig\MyTable_2_myy.csv"
# fits_base_dir = r"A:\seecond_paper\FENGE_HOUXU\fenlei\fits"
# rgb_image_dir = r"A:\111\yolo_data\3805_TEST\3805_TEST_FIG"
# txt_output_dir = r"A:\111\yolo_data\3805_TEST\3805_TEST_TXT"
#
# # 确保输出目录存在
# os.makedirs(txt_output_dir, exist_ok=True)
#
# # 固定参数
# run_id = 3805
#
# # 天文参数配置
# pixel_scale = 0.396  # SDSS像素尺度(arcsec/pixel)
# min_box_size = 15  # 最小标注框(像素)
# max_box_size = 100  # 最大标注框(像素)
# psf_star_threshold = 0.9  # 恒星概率阈值
# class_id = 0  # 目标类别ID
# conf_threshold = 0.5  # 目标置信度阈值
# nms_threshold = 0.3  # NMS重叠阈值
#
# # 星等限制配置
# mag_threshold = 22  # 星等阈值（小于等于此值的目标将被保留）
# mag_band = 'r'  # 使用的波段（'u', 'g', 'r', 'i', 'z'）
#
#
# def calculate_box_size(row):
#     """动态计算标注框尺寸"""
#     # 恒星处理 - 使用固定小尺寸
#     if 'probPSF' in row and row['probPSF'] > psf_star_threshold:
#         return min_box_size
#
#     # 星系处理：使用Petrosian半径计算框大小
#     if 'petroR90_r' in row and not pd.isna(row['petroR90_r']):
#         # 将角秒转换为像素
#         r90_pixels = row['petroR90_r'] / pixel_scale
#         # 使用3倍R90作为框大小
#         box_size = r90_pixels * 3
#         # 限制在最小和最大值之间
#         return np.clip(box_size, min_box_size, max_box_size)
#
#     # 如果无法确定大小，使用默认中等尺寸
#     return 18
#
#
# def non_max_suppression(boxes, scores, threshold):
#     """
#     非极大值抑制(NMS)算法
#     :param boxes: 框列表 [x, y, w, h]
#     :param scores: 置信度分数列表
#     :param threshold: IoU阈值
#     :return: 保留的索引列表
#     """
#     if len(boxes) == 0:
#         return []
#
#     # 将框坐标转换为(x1, y1, x2, y2)格式
#     boxes = np.array(boxes)
#     x1 = boxes[:, 0] - boxes[:, 2] / 2
#     y1 = boxes[:, 1] - boxes[:, 3] / 2
#     x2 = boxes[:, 0] + boxes[:, 2] / 2
#     y2 = boxes[:, 1] + boxes[:, 3] / 2
#
#     # 计算每个框的面积
#     areas = (x2 - x1) * (y2 - y1)
#
#     # 按置信度分数降序排序
#     indices = np.argsort(scores)[::-1]
#
#     keep = []
#     while len(indices) > 0:
#         # 取当前最高分数的框
#         i = indices[0]
#         keep.append(i)
#
#         # 计算当前框与其他框的IoU
#         xx1 = np.maximum(x1[i], x1[indices[1:]])
#         yy1 = np.maximum(y1[i], y1[indices[1:]])
#         xx2 = np.minimum(x2[i], x2[indices[1:]])
#         yy2 = np.minimum(y2[i], y2[indices[1:]])
#
#         w = np.maximum(0.0, xx2 - xx1)
#         h = np.maximum(0.0, yy2 - yy1)
#         intersection = w * h
#
#         iou = intersection / (areas[i] + areas[indices[1:]] - intersection)
#
#         # 保留IoU小于阈值的框
#         idx = np.where(iou <= threshold)[0]
#         indices = indices[idx + 1]
#
#     return keep
#
#
# def process_field(rgb_image_path, df, run_id):
#     """处理单个场次的合成图像"""
#     # 从文件名提取field_id和camcol
#     filename = os.path.basename(rgb_image_path)
#
#     # 尝试匹配不同的文件名格式
#     if '_frame-irg-' in filename:
#         # 格式: _frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         if len(parts) < 5:
#             print(f"无法解析文件名: {filename}")
#             return False
#         try:
#             camcol = int(parts[-2])
#             field_id = int(parts[-1].split('.')[0])
#         except ValueError:
#             print(f"从文件名 {filename} 中提取camcol或field_id失败")
#             return False
#     elif 'frame-irg-' in filename:
#         # 格式: frame-irg-003704-1-0011.jpg
#         parts = filename.split('-')
#         if len(parts) < 5:
#             print(f"无法解析文件名: {filename}")
#             return False
#         try:
#             camcol = int(parts[-2])
#             field_id = int(parts[-1].split('.')[0])
#         except ValueError:
#             print(f"从文件名 {filename} 中提取camcol或field_id失败")
#             return False
#     else:
#         print(f"无法识别的文件名格式: {filename}")
#         return False
#
#     print(f"\n{'=' * 80}")
#     print(f"处理场次: camcol={camcol}, field={field_id} (文件: {filename})")
#
#     # 构建三个波段的文件路径
#     band_files = {
#         'g': f"frame-g-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'r': f"frame-r-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2",
#         'i': f"frame-i-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2"
#     }
#
#     # 1. 筛选当前场次的目标
#     try:
#         # 同时筛选指定场次和相机列
#         filtered_df = df[(df['field'] == field_id) & (df['camcol'] == camcol)]
#         print(f"场次 {field_id}, 相机列 {camcol} 的目标数量: {len(filtered_df)}")
#
#         # 如果没有找到匹配的目标
#         if len(filtered_df) == 0:
#             print(f"警告: 没有找到场次 {field_id} 相机列 {camcol} 的目标")
#             # 尝试仅按场次查找作为备用方案
#             filtered_df = df[df['field'] == field_id]
#             if len(filtered_df) > 0:
#                 print(f"找到场次 {field_id} 的目标 (无相机列过滤): {len(filtered_df)}")
#                 print(f"这些目标来自相机列: {filtered_df['camcol'].unique()}")
#             else:
#                 print(f"错误: 没有找到场次 {field_id} 的任何目标")
#                 return False
#
#         df_field = filtered_df
#
#         # 处理星等数据
#         mag_column = f'psfMag_{mag_band}'
#         if mag_column in df_field.columns:
#             # 计算星等分布（包括无效值）
#             mag_values = df_field[mag_column]
#             if len(mag_values) > 0:
#                 # 排除无效值计算统计信息
#                 valid_mag_values = mag_values[mag_values != -9999.0].dropna()
#                 if len(valid_mag_values) > 0:
#                     mag_min = valid_mag_values.min()
#                     mag_max = valid_mag_values.max()
#                     mag_mean = valid_mag_values.mean()
#                     print(f"{mag_band}波段星等范围: {mag_min:.2f} - {mag_max:.2f}, 平均值: {mag_mean:.2f}")
#                 else:
#                     print(f"警告: 没有有效的星等值")
#
#                 # 统计无效星等目标数量
#                 invalid_count = (df_field[mag_column] == -9999.0).sum()
#                 print(f"无效星等值数量: {invalid_count}")
#
#             # 过滤目标：保留星等值≤mag_threshold的目标，以及星等值为-9999.0的目标
#             targets = df_field[(df_field[mag_column] <= mag_threshold) | (df_field[mag_column] == -9999.0)].copy()
#             print(f"应用星等限制: ≤{mag_threshold}或无效值 (保留目标: {len(targets)}/{len(df_field)})")
#         else:
#             targets = df_field.copy()
#             print(f"警告: 数据中不存在列 {mag_column}，使用所有目标")
#
#         # 计算动态框大小
#         targets['box_size'] = targets.apply(calculate_box_size, axis=1)
#
#         # 保存目标信息
#         targets = targets[['ra', 'dec', 'box_size', 'probPSF', 'petroR90_r', mag_column]]
#         # 如果有其他波段星等信息，也保留
#         for band in ['u', 'g', 'r', 'i', 'z']:
#             col_name = f'psfMag_{band}'
#             if col_name in df_field.columns and col_name != mag_column:
#                 targets[col_name] = df_field[col_name]
#
#         print(f"最终有效目标数量: {len(targets)}")
#         print(
#             f"框大小统计: 最小值={targets['box_size'].min():.1f}, 最大值={targets['box_size'].max():.1f}, 平均值={targets['box_size'].mean():.1f}")
#
#     except Exception as e:
#         print(f"目标筛选失败: {str(e)}")
#         return False
#
#     # 2. 获取r波段的WCS信息
#     r_band_path = os.path.join(fits_base_dir, band_files['r'])
#
#     if not os.path.exists(r_band_path):
#         print(f"警告: r波段文件不存在: {r_band_path}")
#         return False
#
#     try:
#         with fits.open(r_band_path) as hdul:
#             # 存储WCS
#             wcs_r = WCS(hdul[0].header)
#             r_data = hdul[0].data.astype(np.float32)
#             r_height, r_width = r_data.shape
#             print(f"r波段图像尺寸: {r_width}x{r_height}")
#     except Exception as e:
#         print(f"读取r波段FITS文件失败: {str(e)}")
#         return False
#
#     # 3. 处理目标并生成YOLO标注
#     try:
#         # 准备NMS输入数据
#         boxes = []
#         scores = []
#         valid_targets = []
#
#         # 添加验证统计信息
#         conversion_stats = {
#             'total_targets': len(targets),
#             'out_of_bounds': 0,
#             'invalid_coords': 0,
#             'in_image': 0
#         }
#
#         # 收集所有有效目标（使用r波段的WCS）
#         for _, row in targets.iterrows():
#             try:
#                 pix_coords = wcs_r.wcs_world2pix([[row['ra'], row['dec']]], 0)[0]
#                 x, y = pix_coords
#
#                 # 验证坐标有效性
#                 if not np.isfinite(x) or not np.isfinite(y):
#                     conversion_stats['invalid_coords'] += 1
#                     continue
#
#                 box_size = row['box_size']
#
#                 # 调整Y坐标以匹配图像坐标系（原点在左上角）
#                 y_img = r_height - y  # 将FITS坐标转换为图像坐标
#
#                 # 检查目标是否在图像范围内
#                 if 0 <= x < r_width and 0 <= y_img < r_height:
#                     # 计算置信度（使用恒星概率或固定值）
#                     if 'probPSF' in row and not pd.isna(row['probPSF']):
#                         score = row['probPSF']  # 恒星使用probPSF
#                     else:
#                         score = 0.8  # 星系使用固定置信度
#
#                     # 使用调整后的坐标
#                     boxes.append([x, y_img, box_size, box_size])
#                     scores.append(score)
#                     valid_targets.append(row)
#                     conversion_stats['in_image'] += 1
#                 else:
#                     conversion_stats['out_of_bounds'] += 1
#
#             except Exception as e:
#                 print(f"坐标转换错误: {str(e)}")
#                 conversion_stats['invalid_coords'] += 1
#
#         # 输出验证统计信息
#         print("\n=== 坐标转换验证 ===")
#         print(f"总目标数: {conversion_stats['total_targets']}")
#         print(f"成功转换坐标: {conversion_stats['in_image'] + conversion_stats['out_of_bounds']}")
#         print(f"无效坐标: {conversion_stats['invalid_coords']}")
#         print(f"图像内目标: {conversion_stats['in_image']}")
#         print(f"图像外目标: {conversion_stats['out_of_bounds']}")
#
#         # 应用非极大值抑制
#         if len(boxes) > 0:
#             keep_indices = non_max_suppression(boxes, scores, nms_threshold)
#             print(f"应用NMS后保留目标: {len(keep_indices)}/{len(boxes)}")
#
#             # 生成YOLO标注文件
#             txt_filename = os.path.basename(rgb_image_path).replace('.jpg', '.txt')
#             txt_output_path = os.path.join(txt_output_dir, txt_filename)
#
#             with open(txt_output_path, 'w') as f:
#                 for idx in keep_indices:
#                     row = valid_targets[idx]
#                     x, y_img, box_size, _ = boxes[idx]
#
#                     # 转换为YOLO格式（归一化坐标）
#                     x_center = x / r_width
#                     y_center = y_img / r_height
#                     box_w = box_size / r_width
#                     box_h = box_size / r_height
#
#                     f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {box_w:.6f} {box_h:.6f}\n")
#
#             print(f"已生成YOLO标注文件: {txt_output_path}")
#             return True
#         else:
#             print("警告: 没有有效的目标框需要生成标注")
#             return False
#
#     except Exception as e:
#         print(f"处理目标失败: {str(e)}")
#         return False
#
#
# def main():
#     """主函数"""
#     # 读取CSV数据
#     try:
#         df = pd.read_csv(csv_path)
#         print(f"成功加载CSV数据，总记录数: {len(df)}")
#     except Exception as e:
#         print(f"CSV读取失败: {str(e)}")
#         return
#
#     # 获取所有合成图像路径
#     rgb_images = glob.glob(os.path.join(rgb_image_dir, '*.jpg'))
#     print(f"找到 {len(rgb_images)} 个合成图像文件")
#
#     if not rgb_images:
#         print("错误: 没有找到任何合成图像文件")
#         return
#
#     # 处理每个合成图像
#     success_count = 0
#     failure_count = 0
#
#     for i, image_path in enumerate(rgb_images):
#         print(f"\n\n处理图像 {i + 1}/{len(rgb_images)}: {os.path.basename(image_path)}")
#
#         # 处理当前图像
#         result = process_field(image_path, df, run_id)
#
#         if result:
#             success_count += 1
#         else:
#             failure_count += 1
#             # 如果处理失败，记录日志
#             print(f"处理失败: {os.path.basename(image_path)}")
#
#     # 输出处理结果统计
#     print("\n" + "=" * 80)
#     print("处理结果汇总:")
#     print(f"成功处理的图像: {success_count}")
#     print(f"处理失败的图像: {failure_count}")
#     print(f"总计处理的图像: {len(rgb_images)}")
#     print("=" * 80)
#
#
# if __name__ == "__main__":
#     main()
import pandas as pd
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
import os
import glob
import matplotlib.pyplot as plt
from matplotlib import font_manager

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号

# 配置路径
csv_paths = [
    r"E:\yolo datases\MyTable_uncross_run3704.csv",
    r"E:\yolo datases\MyTable_uncross_run3705.csv",
    r"E:\yolo datases\MyTable_uncross_run3804.csv"
]
fits_base_dir = r"A:\second_paper_last_version\last_version_fits"
rgb_image_dir = r"A:\second_paper_last_version\last_version_figs"
txt_output_dir = r"A:\second_paper_last_version\last_version_txt"

# 确保输出目录存在
os.makedirs(txt_output_dir, exist_ok=True)

# 固定参数
runs = [3704, 3705, 3804]  # 支持的run列表

# 天文参数配置
pixel_scale = 0.396  # SDSS像素尺度(arcsec/pixel)
min_box_size = 15  # 最小标注框(像素)
max_box_size = 100  # 最大标注框(像素)
psf_star_threshold = 0.9  # 恒星概率阈值
class_id = 0  # 目标类别ID
conf_threshold = 0.5  # 目标置信度阈值
nms_threshold = 0.3  # NMS重叠阈值

# 星等限制配置
mag_threshold = 22  # 星等阈值（小于等于此值的目标将被保留）
mag_band = 'r'  # 使用的波段


def calculate_box_size(row):
    """根据目标类型和星等值计算标注框尺寸"""
    # 1. 处理星系目标（非恒星且具有有效的petroR90_r值）
    is_star = 'probPSF' in row and not pd.isna(row['probPSF']) and row['probPSF'] > psf_star_threshold
    has_valid_petro = 'petroR90_r' in row and not pd.isna(row['petroR90_r']) and row['petroR90_r'] > 0

    if not is_star and has_valid_petro:
        # 将角秒转换为像素
        r90_pixels = row['petroR90_r'] / pixel_scale
        # 使用3倍R90作为框大小
        box_size = r90_pixels * 3
        # 限制在最小和最大值之间
        return np.clip(box_size, min_box_size, max_box_size)

    # 2. 处理其他目标（恒星和没有有效petroR90_r的星系）
    if 'psfMag_r' in row and not pd.isna(row['psfMag_r']) and row['psfMag_r'] > -999:
        psfmag_r = row['psfMag_r']


        # 根据psfMag_r值确定框大小
        if 0 <= psfmag_r < 13:
            return 90
        elif 13 <= psfmag_r < 15:
            return 40
        elif 15 <= psfmag_r < 17:
            return 28
        elif 17 <= psfmag_r < 18:
            return 26
        elif 18 <= psfmag_r < 19:
            return 24
        elif 19 <= psfmag_r < 21:
            return 20
        elif 21 <= psfmag_r <= 22:
            return 16

    # 如果所有条件都不满足，返回None（不标注）
    return None

def non_max_suppression(boxes, scores, threshold):
    """
    非极大值抑制(NMS)算法
    :param boxes: 框列表 [x, y, w, h]
    :param scores: 置信度分数列表
    :param threshold: IoU阈值
    :return: 保留的索引列表
    """
    if len(boxes) == 0:
        return []

    # 将框坐标转换为(x1, y1, x2, y2)格式
    boxes = np.array(boxes)
    x1 = boxes[:, 0] - boxes[:, 2] / 2
    y1 = boxes[:, 1] - boxes[:, 3] / 2
    x2 = boxes[:, 0] + boxes[:, 2] / 2
    y2 = boxes[:, 1] + boxes[:, 3] / 2

    # 计算每个框的面积
    areas = (x2 - x1) * (y2 - y1)

    # 按置信度分数降序排序
    indices = np.argsort(scores)[::-1]

    keep = []
    while len(indices) > 0:
        # 取当前最高分数的框
        i = indices[0]
        keep.append(i)

        # 计算当前框与其他框的IoU
        xx1 = np.maximum(x1[i], x1[indices[1:]])
        yy1 = np.maximum(y1[i], y1[indices[1:]])
        xx2 = np.minimum(x2[i], x2[indices[1:]])
        yy2 = np.minimum(y2[i], y2[indices[1:]])

        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        intersection = w * h

        iou = intersection / (areas[i] + areas[indices[1:]] - intersection)

        # 保留IoU小于阈值的框
        idx = np.where(iou <= threshold)[0]
        indices = indices[idx + 1]

    return keep


def parse_filename(filename):
    """解析RGB图像文件名，提取run_id, camcol, field_id"""
    # 去掉扩展名
    basename = os.path.splitext(filename)[0]

    # 分割文件名
    parts = basename.split('-')

    # 检查文件名格式
    if len(parts) < 5:
        # 尝试另一种分割方式
        if '_' in basename:
            parts = basename.split('_')
            if len(parts) < 5:
                print(f"无法解析文件名: {filename}")
                return None, None, None

    try:
        # 从后往前提取字段
        field_id = int(parts[-1])
        camcol = int(parts[-2])
        run_str = parts[-3]

        # 处理可能的数字格式
        if run_str.startswith('00'):
            run_id = int(run_str)
        else:
            # 尝试直接转换
            run_id = int(run_str)

        return run_id, camcol, field_id
    except (ValueError, IndexError) as e:
        print(f"解析文件名 {filename} 失败: {str(e)}")
        return None, None, None


def process_field(rgb_image_path, df):
    """处理单个场次的合成图像"""
    # 从文件名提取run_id, camcol和field_id
    filename = os.path.basename(rgb_image_path)
    run_id, camcol, field_id = parse_filename(filename)

    if run_id is None or camcol is None or field_id is None:
        print(f"跳过无法解析的文件: {filename}")
        return False

    # 检查run_id是否在支持的范围内
    if run_id not in runs:
        print(f"跳过不支持的run_id: {run_id} (文件: {filename})")
        return False

    print(f"\n{'=' * 80}")
    print(f"处理场次: run={run_id}, camcol={camcol}, field={field_id} (文件: {filename})")

    # 1. 筛选当前场次的目标
    try:
        # 同时筛选指定run、场次和相机列
        filtered_df = df[(df['run'] == run_id) &
                         (df['field'] == field_id) &
                         (df['camcol'] == camcol)]
        print(f"场次 {field_id}, 相机列 {camcol}, run {run_id} 的目标数量: {len(filtered_df)}")

        # 如果没有找到匹配的目标
        if len(filtered_df) == 0:
            print(f"警告: 没有找到run {run_id} 场次 {field_id} 相机列 {camcol} 的目标")
            # 尝试仅按场次查找作为备用方案
            filtered_df = df[(df['run'] == run_id) & (df['field'] == field_id)]
            if len(filtered_df) > 0:
                print(f"找到run {run_id} 场次 {field_id} 的目标 (无相机列过滤): {len(filtered_df)}")
                print(f"这些目标来自相机列: {filtered_df['camcol'].unique()}")
            else:
                print(f"错误: 没有找到run {run_id} 场次 {field_id} 的任何目标")
                return False

        df_field = filtered_df

        # 处理星等数据
        mag_column = f'psfMag_{mag_band}'
        if mag_column in df_field.columns:
            # 过滤无效星等值
            valid_mag = df_field[mag_column] > -999  # 假设-999表示无效值
            targets = df_field[valid_mag & (df_field[mag_column] <= mag_threshold)].copy()
            print(f"应用星等限制: ≤{mag_threshold}且有效值 (保留目标: {len(targets)}/{len(df_field)})")
        else:
            targets = df_field.copy()
            print(f"警告: 数据中不存在列 {mag_column}，使用所有目标")

        # 计算动态框大小
        targets['box_size'] = targets.apply(calculate_box_size, axis=1)

        # 移除无效框大小的目标
        valid_targets = targets[targets['box_size'].notna()]
        invalid_count = len(targets) - len(valid_targets)
        print(f"移除无效框大小的目标: {invalid_count} (有效目标: {len(valid_targets)})")

        # 保存目标信息
        targets = valid_targets[['ra', 'dec', 'box_size', 'probPSF', 'petroR90_r', mag_column]]
        # 如果有其他波段星等信息，也保留
        for band in ['u', 'g', 'r', 'i', 'z']:
            col_name = f'psfMag_{band}'
            if col_name in df_field.columns and col_name != mag_column:
                targets[col_name] = df_field[col_name]

        print(f"最终有效目标数量: {len(targets)}")
        if len(targets) > 0:
            print(
                f"框大小统计: 最小值={targets['box_size'].min():.1f}, 最大值={targets['box_size'].max():.1f}, 平均值={targets['box_size'].mean():.1f}")

    except Exception as e:
        print(f"目标筛选失败: {str(e)}")
        return False

    # 2. 获取r波段的WCS信息
    r_band_file = f"frame-r-{run_id:06d}-{camcol}-{field_id:04d}.fits.bz2"
    r_band_path = os.path.join(fits_base_dir, r_band_file)

    if not os.path.exists(r_band_path):
        print(f"警告: r波段文件不存在: {r_band_path}")
        return False

    try:
        with fits.open(r_band_path) as hdul:
            # 存储WCS
            wcs_r = WCS(hdul[0].header)
            r_data = hdul[0].data.astype(np.float32)
            r_height, r_width = r_data.shape
            print(f"r波段图像尺寸: {r_width}x{r_height}")
    except Exception as e:
        print(f"读取r波段FITS文件失败: {str(e)}")
        return False

    # 3. 处理目标并生成YOLO标注
    try:
        # 准备NMS输入数据
        boxes = []
        scores = []
        valid_targets = []

        # 添加验证统计信息
        conversion_stats = {
            'total_targets': len(targets),
            'out_of_bounds': 0,
            'invalid_coords': 0,
            'in_image': 0
        }

        # 收集所有有效目标（使用r波段的WCS）
        for _, row in targets.iterrows():
            try:
                pix_coords = wcs_r.wcs_world2pix([[row['ra'], row['dec']]], 0)[0]
                x, y = pix_coords

                # 验证坐标有效性
                if not np.isfinite(x) or not np.isfinite(y):
                    conversion_stats['invalid_coords'] += 1
                    continue

                box_size = row['box_size']

                # 调整Y坐标以匹配图像坐标系（原点在左上角）
                y_img = r_height - y  # 将FITS坐标转换为图像坐标

                # 检查目标是否在图像范围内
                if 0 <= x < r_width and 0 <= y_img < r_height:
                    # 计算置信度（使用恒星概率或固定值）
                    if 'probPSF' in row and not pd.isna(row['probPSF']):
                        score = row['probPSF']  # 恒星使用probPSF
                    else:
                        score = 0.8  # 星系使用固定置信度

                    # 使用调整后的坐标
                    boxes.append([x, y_img, box_size, box_size])
                    scores.append(score)
                    valid_targets.append(row)
                    conversion_stats['in_image'] += 1
                else:
                    conversion_stats['out_of_bounds'] += 1

            except Exception as e:
                print(f"坐标转换错误: {str(e)}")
                conversion_stats['invalid_coords'] += 1

        # 输出验证统计信息
        print("\n=== 坐标转换验证 ===")
        print(f"总目标数: {conversion_stats['total_targets']}")
        print(f"成功转换坐标: {conversion_stats['in_image'] + conversion_stats['out_of_bounds']}")
        print(f"无效坐标: {conversion_stats['invalid_coords']}")
        print(f"图像内目标: {conversion_stats['in_image']}")
        print(f"图像外目标: {conversion_stats['out_of_bounds']}")

        # 应用非极大值抑制
        if len(boxes) > 0:
            keep_indices = non_max_suppression(boxes, scores, nms_threshold)
            print(f"应用NMS后保留目标: {len(keep_indices)}/{len(boxes)}")

            # 生成YOLO标注文件
            txt_filename = os.path.basename(rgb_image_path).replace('.jpg', '.txt')
            txt_output_path = os.path.join(txt_output_dir, txt_filename)

            with open(txt_output_path, 'w') as f:
                for idx in keep_indices:
                    row = valid_targets[idx]
                    x, y_img, box_size, _ = boxes[idx]

                    # 转换为YOLO格式（归一化坐标）
                    x_center = x / r_width
                    y_center = y_img / r_height
                    box_w = box_size / r_width
                    box_h = box_size / r_height

                    f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {box_w:.6f} {box_h:.6f}\n")

            print(f"已生成YOLO标注文件: {txt_output_path}")
            return True
        else:
            print("警告: 没有有效的目标框需要生成标注")
            return False

    except Exception as e:
        print(f"处理目标失败: {str(e)}")
        return False


def main():
    """主函数"""
    # 读取所有CSV数据
    all_dfs = []
    for csv_path in csv_paths:
        try:
            df = pd.read_csv(csv_path)
            # 添加run列
            run_id = int(os.path.basename(csv_path).split('_')[-1].replace('run', '').replace('.csv', ''))
            df['run'] = run_id
            all_dfs.append(df)
            print(f"成功加载CSV数据 {csv_path}，记录数: {len(df)}")
        except Exception as e:
            print(f"CSV读取失败 {csv_path}: {str(e)}")
            continue

    if not all_dfs:
        print("错误: 没有成功加载任何CSV数据")
        return

    # 合并所有数据
    combined_df = pd.concat(all_dfs, ignore_index=True)
    print(f"合并后的总记录数: {len(combined_df)}")

    # 获取所有合成图像路径
    rgb_images = glob.glob(os.path.join(rgb_image_dir, '*.jpg'))
    print(f"找到 {len(rgb_images)} 个合成图像文件")

    if not rgb_images:
        print("错误: 没有找到任何合成图像文件")
        return

    # 处理每个合成图像
    success_count = 0
    failure_count = 0

    for i, image_path in enumerate(rgb_images):
        print(f"\n\n处理图像 {i + 1}/{len(rgb_images)}: {os.path.basename(image_path)}")

        # 处理当前图像
        result = process_field(image_path, combined_df)

        if result:
            success_count += 1
        else:
            failure_count += 1
            # 如果处理失败，记录日志
            print(f"处理失败: {os.path.basename(image_path)}")

    # 输出处理结果统计
    print("\n" + "=" * 80)
    print("处理结果汇总:")
    print(f"成功处理的图像: {success_count}")
    print(f"处理失败的图像: {failure_count}")
    print(f"总计处理的图像: {len(rgb_images)}")
    print("=" * 80)


if __name__ == "__main__":
    main()