import os
import random
import shutil
from pathlib import Path

# 设置数据集路径
dataset_dir = Path(r"E:\yolo datases\yolo_point_like_source_dataset")
images_dir = dataset_dir / "images"
labels_dir = dataset_dir / "labels"

# 设置输出目录
output_dir = dataset_dir.parent / r"E:\yolo datases\train_val_test"
output_images = output_dir / "images"
output_labels = output_dir / "labels"

# 创建输出目录结构
(output_images / "train").mkdir(parents=True, exist_ok=True)
(output_images / "val").mkdir(parents=True, exist_ok=True)
(output_images / "test").mkdir(parents=True, exist_ok=True)
(output_labels / "train").mkdir(parents=True, exist_ok=True)
(output_labels / "val").mkdir(parents=True, exist_ok=True)
(output_labels / "test").mkdir(parents=True, exist_ok=True)

# 获取所有图像文件名（不带扩展名）
image_files = [f.stem for f in images_dir.glob("*.*") if f.is_file()]
random.shuffle(image_files)  # 随机打乱顺序

# 计算划分点
total = len(image_files)
train_end = int(total * 0.7)
val_end = train_end + int(total * 0.15)

# 划分数据集
train_files = image_files[:train_end]
val_files = image_files[train_end:val_end]
test_files = image_files[val_end:]

print(f"数据集统计:")
print(f"总样本数: {total}")
print(f"训练集: {len(train_files)} ({len(train_files) / total:.1%})")
print(f"验证集: {len(val_files)} ({len(val_files) / total:.1%})")
print(f"测试集: {len(test_files)} ({len(test_files) / total:.1%})")


# 复制图像和标签文件
def copy_files(file_list, split_name):
    for file_stem in file_list:
        # 查找原始图像文件（支持多种格式）
        for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
            src_img = images_dir / (file_stem + ext)
            if src_img.exists():
                dst_img = output_images / split_name / src_img.name
                shutil.copy2(src_img, dst_img)
                break

        # 复制标签文件
        src_label = labels_dir / (file_stem + ".txt")
        if src_label.exists():
            dst_label = output_labels / split_name / src_label.name
            shutil.copy2(src_label, dst_label)


# 复制各个划分集的文件
copy_files(train_files, "train")
copy_files(val_files, "val")
copy_files(test_files, "test")

# 查找并复制classes文件
classes_files = list(labels_dir.glob("classes*.txt"))
if classes_files:
    for classes_file in classes_files:
        # 复制到labels根目录
        shutil.copy2(classes_file, output_labels / classes_file.name)

        # 复制到各个子目录
        for split in ["train", "val", "test"]:
            shutil.copy2(classes_file, output_labels / split / classes_file.name)
    print(f"已复制 {len(classes_files)} 个classes文件")
else:
    print("警告: 未找到classes文件!")

print(f"\n数据集划分完成! 已保存到: {output_dir}")