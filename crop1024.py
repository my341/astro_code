#
#
# import os
# import cv2
# import numpy as np
# import shutil
# from tqdm import tqdm
#
#
# def crop_image_and_label(image_path, label_path, output_img_dir, output_label_dir):
#     """
#     裁剪单张图像及其对应的标签文件为1024x1024
#     """
#     crop_size = 512  # 固定裁剪尺寸为1024x1024
#
#     # 读取原始图像
#     img = cv2.imread(image_path)
#     if img is None:
#         print(f"无法读取图像: {image_path}")
#         return
#
#     orig_h, orig_w = img.shape[:2]
#
#     # 计算裁剪网格（考虑边界处理）
#     crop_w, crop_h = crop_size, crop_size
#     num_cols = max(1, orig_w // crop_w)
#     num_rows = max(1, orig_h // crop_h)
#
#     # 计算重叠量（确保覆盖整个图像）
#     overlap_w = 0
#     overlap_h = 0
#     if orig_w % crop_w != 0:
#         overlap_w = (crop_w - (orig_w % crop_w)) // (num_cols - 1) if num_cols > 1 else 0
#     if orig_h % crop_h != 0:
#         overlap_h = (crop_h - (orig_h % crop_h)) // (num_rows - 1) if num_rows > 1 else 0
#
#     # 处理标签数据
#     labels = []
#     if os.path.exists(label_path):
#         with open(label_path, 'r') as f:
#             for line in f:
#                 parts = line.strip().split()
#                 if len(parts) >= 5:
#                     class_id = int(parts[0])
#                     # 转换为绝对坐标
#                     x_center = float(parts[1]) * orig_w
#                     y_center = float(parts[2]) * orig_h
#                     width = float(parts[3]) * orig_w
#                     height = float(parts[4]) * orig_h
#
#                     # 计算边界框坐标
#                     x_min = x_center - width / 2
#                     y_min = y_center - height / 2
#                     x_max = x_center + width / 2
#                     y_max = y_center + height / 2
#
#                     labels.append({
#                         'class_id': class_id,
#                         'x_min': x_min,
#                         'y_min': y_min,
#                         'x_max': x_max,
#                         'y_max': y_max
#                     })
#
#     # 裁剪图像并处理标签
#     crop_index = 0
#     for row in range(num_rows):
#         for col in range(num_cols):
#             # 计算裁剪区域（考虑重叠）
#             x_start = col * (crop_w - overlap_w)
#             y_start = row * (crop_h - overlap_h)
#
#             # 确保不超过图像边界
#             x_start = min(x_start, orig_w - crop_w)
#             y_start = min(y_start, orig_h - crop_h)
#
#             x_end = x_start + crop_w
#             y_end = y_start + crop_h
#
#             # 裁剪图像
#             crop_img = img[y_start:y_end, x_start:x_end]
#
#             # 处理当前裁剪区域的标签
#             crop_labels = []
#             for label in labels:
#                 # 检查标签是否在当前裁剪区域内
#                 if (label['x_min'] < x_end and label['x_max'] > x_start and
#                         label['y_min'] < y_end and label['y_max'] > y_start):
#
#                     # 计算裁剪区域内的坐标
#                     crop_x_min = max(label['x_min'], x_start) - x_start
#                     crop_y_min = max(label['y_min'], y_start) - y_start
#                     crop_x_max = min(label['x_max'], x_end) - x_start
#                     crop_y_max = min(label['y_max'], y_end) - y_start
#
#                     # 计算中心点和宽高（相对值）
#                     width = crop_x_max - crop_x_min
#                     height = crop_y_max - crop_y_min
#                     x_center = (crop_x_min + crop_x_max) / 2 / crop_w
#                     y_center = (crop_y_min + crop_y_max) / 2 / crop_h
#                     width_rel = width / crop_w
#                     height_rel = height / crop_h
#
#                     # 确保标签在有效范围内
#                     if width_rel > 0.001 and height_rel > 0.001:  # 避免过小的目标
#                         crop_labels.append(
#                             f"{label['class_id']} {x_center:.6f} {y_center:.6f} {width_rel:.6f} {height_rel:.6f}")
#
#             # 生成文件名
#             base_name = os.path.splitext(os.path.basename(image_path))[0]
#             crop_img_name = f"{base_name}_{row}_{col}.jpg"
#             crop_label_name = f"{base_name}_{row}_{col}.txt"
#
#             # 保存裁剪后的图像
#             cv2.imwrite(os.path.join(output_img_dir, crop_img_name), crop_img)
#
#             # 保存裁剪后的标签
#             with open(os.path.join(output_label_dir, crop_label_name), 'w') as f:
#                 if crop_labels:
#                     f.write("\n".join(crop_labels))
#                 else:
#                     # 创建空标签文件
#                     f.write("")
#
#             crop_index += 1
#
#
# def process_dataset_set(input_images_dir, input_labels_dir, output_images_dir, output_labels_dir, dataset_type):
#     """
#     处理单个数据集（训练集/验证集/测试集）
#     """
#     # 设置输入路径
#     input_img_dir = os.path.join(input_images_dir, dataset_type)
#     input_label_dir = os.path.join(input_labels_dir, dataset_type)
#
#     # 检查路径是否存在
#     if not os.path.exists(input_img_dir):
#         print(f"图像目录不存在: {input_img_dir}")
#         return
#     if not os.path.exists(input_label_dir):
#         print(f"标签目录不存在: {input_label_dir}")
#         return
#
#     # 创建输出目录
#     output_img_dir = os.path.join(output_images_dir, dataset_type)
#     output_label_dir = os.path.join(output_labels_dir, dataset_type)
#     os.makedirs(output_img_dir, exist_ok=True)
#     os.makedirs(output_label_dir, exist_ok=True)
#
#     # 处理所有图像
#     print(f"\n处理 {dataset_type} 数据集...")
#     image_files = [f for f in os.listdir(input_img_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
#
#     for img_file in tqdm(image_files, desc=f"处理 {dataset_type}"):
#         img_path = os.path.join(input_img_dir, img_file)
#         label_path = os.path.join(input_label_dir, os.path.splitext(img_file)[0] + '.txt')
#
#         # 处理单张图像
#         crop_image_and_label(img_path, label_path, output_img_dir, output_label_dir)
#
#
# def main():
#     # 配置路径
#     input_base_dir = r"E:\yolo datases\crop_1024"  # 替换为你的数据集根目录
#     output_base_dir = "E:\yolo datases\crop_512"  # 替换为输出目录
#
#     # 定义目录结构
#     input_images = os.path.join(input_base_dir, "images")
#     input_labels = os.path.join(input_base_dir, "labels")
#
#     output_images = os.path.join(output_base_dir, "images")
#     output_labels = os.path.join(output_base_dir, "labels")
#
#     # 数据集类型
#     dataset_types = ['train', 'val', 'test']
#
#     # 处理所有数据集
#     for dataset_type in dataset_types:
#         process_dataset_set(
#             input_images,
#             input_labels,
#             output_images,
#             output_labels,
#             dataset_type
#         )
#
#     # 复制原始目录结构中的其他文件
#     print("\n复制其他文件...")
#     for root, dirs, files in os.walk(input_base_dir):
#         for file in files:
#             if file.lower().endswith(('.txt', '.yaml', '.json', '.csv')):
#                 rel_path = os.path.relpath(root, input_base_dir)
#                 src_path = os.path.join(root, file)
#                 dst_path = os.path.join(output_base_dir, rel_path, file)
#                 os.makedirs(os.path.dirname(dst_path), exist_ok=True)
#                 shutil.copy2(src_path, dst_path)
#
#     print("\n处理完成！")
#     print(f"原始数据集: {input_base_dir}")
#     print(f"裁剪后数据集: {output_base_dir}")
#     print(f"图像目录: {output_images}")
#     print(f"标签目录: {output_labels}")
#
#
# if __name__ == "__main__":
#     main()
import os
import cv2
import numpy as np
import shutil
from tqdm import tqdm


def crop_image_and_label(image_path, label_path, output_img_dir, output_label_dir):
    """
    裁剪单张图像及其对应的标签文件为512x512
    """
    crop_size = 512  # 固定裁剪尺寸为512x512

    # 读取原始图像
    img = cv2.imread(image_path)
    if img is None:
        print(f"无法读取图像: {image_path}")
        return

    orig_h, orig_w = img.shape[:2]

    # 计算裁剪网格（考虑边界处理）
    crop_w, crop_h = crop_size, crop_size
    num_cols = max(1, orig_w // crop_w)
    num_rows = max(1, orig_h // crop_h)

    # 计算重叠量（确保覆盖整个图像）
    overlap_w = 0
    overlap_h = 0
    if orig_w % crop_w != 0:
        overlap_w = (crop_w - (orig_w % crop_w)) // (num_cols - 1) if num_cols > 1 else 0
    if orig_h % crop_h != 0:
        overlap_h = (crop_h - (orig_h % crop_h)) // (num_rows - 1) if num_rows > 1 else 0

    # 处理标签数据
    labels = []
    if os.path.exists(label_path):
        with open(label_path, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 5:
                    class_id = int(parts[0])
                    # 转换为绝对坐标
                    x_center = float(parts[1]) * orig_w
                    y_center = float(parts[2]) * orig_h
                    width = float(parts[3]) * orig_w
                    height = float(parts[4]) * orig_h

                    # 计算边界框坐标
                    x_min = x_center - width / 2
                    y_min = y_center - height / 2
                    x_max = x_center + width / 2
                    y_max = y_center + height / 2

                    labels.append({
                        'class_id': class_id,
                        'x_min': x_min,
                        'y_min': y_min,
                        'x_max': x_max,
                        'y_max': y_max
                    })

    # 裁剪图像并处理标签
    crop_index = 0
    for row in range(num_rows):
        for col in range(num_cols):
            # 计算裁剪区域（考虑重叠）
            x_start = col * (crop_w - overlap_w)
            y_start = row * (crop_h - overlap_h)

            # 确保不超过图像边界
            x_start = min(x_start, orig_w - crop_w)
            y_start = min(y_start, orig_h - crop_h)

            x_end = x_start + crop_w
            y_end = y_start + crop_h

            # 裁剪图像
            crop_img = img[y_start:y_end, x_start:x_end]

            # 处理当前裁剪区域的标签
            crop_labels = []
            for label in labels:
                # 检查标签是否在当前裁剪区域内
                if (label['x_min'] < x_end and label['x_max'] > x_start and
                        label['y_min'] < y_end and label['y_max'] > y_start):

                    # 计算裁剪区域内的坐标
                    crop_x_min = max(label['x_min'], x_start) - x_start
                    crop_y_min = max(label['y_min'], y_start) - y_start
                    crop_x_max = min(label['x_max'], x_end) - x_start
                    crop_y_max = min(label['y_max'], y_end) - y_start

                    # 计算中心点和宽高（相对值）
                    width = crop_x_max - crop_x_min
                    height = crop_y_max - crop_y_min
                    x_center = (crop_x_min + crop_x_max) / 2 / crop_w
                    y_center = (crop_y_min + crop_y_max) / 2 / crop_h
                    width_rel = width / crop_w
                    height_rel = height / crop_h

                    # 确保标签在有效范围内
                    if width_rel > 0.001 and height_rel > 0.001:  # 避免过小的目标
                        crop_labels.append(
                            f"{label['class_id']} {x_center:.6f} {y_center:.6f} {width_rel:.6f} {height_rel:.6f}")

            # 生成文件名
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            crop_img_name = f"{base_name}_{row}_{col}.jpg"
            crop_label_name = f"{base_name}_{row}_{col}.txt"

            # 保存裁剪后的图像
            cv2.imwrite(os.path.join(output_img_dir, crop_img_name), crop_img)

            # 保存裁剪后的标签
            with open(os.path.join(output_label_dir, crop_label_name), 'w') as f:
                if crop_labels:
                    f.write("\n".join(crop_labels))
                else:
                    # 创建空标签文件
                    f.write("")

            crop_index += 1


def process_single_folder(input_img_dir, input_label_dir, output_img_dir, output_label_dir):
    """
    处理单个文件夹中的图像和标签
    """
    # 检查路径是否存在
    if not os.path.exists(input_img_dir):
        print(f"图像目录不存在: {input_img_dir}")
        return
    if not os.path.exists(input_label_dir):
        print(f"标签目录不存在: {input_label_dir}")
        return

    # 创建输出目录
    os.makedirs(output_img_dir, exist_ok=True)
    os.makedirs(output_label_dir, exist_ok=True)

    # 处理所有图像
    print(f"\n处理图像文件夹: {input_img_dir}")
    image_files = [f for f in os.listdir(input_img_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]

    for img_file in tqdm(image_files, desc="处理图像"):
        img_path = os.path.join(input_img_dir, img_file)
        label_file = os.path.splitext(img_file)[0] + '.txt'
        label_path = os.path.join(input_label_dir, label_file)

        # 处理单张图像
        crop_image_and_label(img_path, label_path, output_img_dir, output_label_dir)


def main():
    # 配置路径 - 直接使用您提供的两个文件夹路径
    input_img_dir = r"A:\second_paper_last_version\3805test\3805testfig"
    input_label_dir = r"A:\second_paper_last_version\3805test\3805testtxt"

    # 输出目录 - 您可以根据需要修改
    output_img_dir = r"A:\second_paper_last_version\3805test\last_version_crop512_fig"
    output_label_dir = r"A:\second_paper_last_version\3805test\last_version_crop512_txt"

    # 处理单个文件夹
    process_single_folder(
        input_img_dir,
        input_label_dir,
        output_img_dir,
        output_label_dir
    )

    print("\n处理完成！")
    print(f"原始图像目录: {input_img_dir}")
    print(f"原始标签目录: {input_label_dir}")
    print(f"裁剪后图像目录: {output_img_dir}")
    print(f"裁剪后标签目录: {output_label_dir}")


if __name__ == "__main__":
    main()