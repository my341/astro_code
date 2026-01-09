import os
import shutil
import pandas as pd
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
import warnings

warnings.filterwarnings('ignore')


# 1. 读取555.png中的要求
def extract_requirements(image_path):
    """从555.png图像中提取类别分布要求"""
    img = Image.open(image_path)
    plt.figure(figsize=(10, 6))
    plt.imshow(np.array(img))
    plt.axis('off')
    plt.show()

    print("请根据显示的图像输入每个类别的样本数量要求（格式：类别:数量, 类别:数量,...）")
    print("示例输入: 0:200, 1:150, 2:300, 3:250, 4:200, 5:150, 6:100, 7:50")
    requirements = input("请输入要求: ")

    # 解析输入
    class_requirements = {}
    for item in requirements.split(','):
        cls, count = item.split(':')
        class_requirements[int(cls.strip())] = int(count.strip())

    return class_requirements


# 2. 处理CSV文件并筛选符合条件的样本
def filter_samples(csv_path, requirements):
    """根据555.png中的要求筛选符合条件的样本"""
    df = pd.read_csv(csv_path)

    # 打印列名帮助确认
    print("CSV文件列名:", df.columns.tolist())

    # 获取类别列（根据实际情况调整）
    print("请确认类别列名（通常包含class或分类标签）")
    class_column = input("请输入类别列名: ")

    # 验证类别列存在
    if class_column not in df.columns:
        raise ValueError(f"列名 '{class_column}' 不存在于CSV文件中")

    # 筛选符合条件的样本
    filtered = {}
    for cls, req_count in requirements.items():
        class_samples = df[df[class_column] == cls]
        if len(class_samples) < req_count:
            print(f"警告: 类别 {cls} 只有 {len(class_samples)} 个样本, 小于要求的 {req_count}")
        filtered[cls] = class_samples.head(req_count)

    return filtered, class_column


# 3. 查找并复制图像
def find_and_copy_images(samples_dict, class_column, output_root):
    """查找并复制符合条件的图像到目标文件夹"""
    base_dirs = [
        r"A:\decals\gz_decals_dr5_png_part2",
        r"A:\decals\gz_decals_dr5_png_part4"
    ]

    # 创建输出目录结构
    os.makedirs(output_root, exist_ok=True)
    for cls in samples_dict.keys():
        os.makedirs(os.path.join(output_root, 'train', str(cls)), exist_ok=True)
        os.makedirs(os.path.join(output_root, 'val', str(cls)), exist_ok=True)
        os.makedirs(os.path.join(output_root, 'test', str(cls)), exist_ok=True)

    # 遍历所有类别
    for cls, samples_df in samples_dict.items():
        print(f"\n处理类别 {cls}:")
        copied_count = 0

        for _, row in samples_df.iterrows():
            iauname = row['iauname']
            prefix = iauname[:4]

            # 在可能的目录中查找图像
            found = False
            for base_dir in base_dirs:
                folder_path = os.path.join(base_dir, prefix)
                if not os.path.exists(folder_path):
                    continue

                # 尝试可能的文件名变体
                possible_filenames = [
                    f"{iauname}.png",
                    f"{iauname.replace('.', '_')}.png",
                    f"{iauname.replace('.', '-')}.png"
                ]

                for filename in possible_filenames:
                    src_path = os.path.join(folder_path, filename)
                    if os.path.exists(src_path):
                        # 确定目标子集 (80%训练, 10%验证, 10%测试)
                        rand = np.random.random()
                        subset = 'train' if rand < 0.8 else 'val' if rand < 0.9 else 'test'

                        dest_dir = os.path.join(output_root, subset, str(cls))
                        dest_path = os.path.join(dest_dir, filename)

                        shutil.copy2(src_path, dest_path)
                        copied_count += 1
                        found = True
                        break
                if found:
                    break

            if not found:
                print(f"未找到图像: {iauname}")

        print(f"成功复制 {copied_count}/{len(samples_df)} 个样本")

    return output_root


# 4. 主函数
def main():
    # 步骤1: 从555.png提取要求
    requirements = extract_requirements("555.png")
    print("类别要求:", requirements)

    # 步骤2: 处理CSV文件
    csv_path = r"E:\gzdecals\gz_decals_volunteers_5.csv"
    samples_dict, class_column = filter_samples(csv_path, requirements)

    # 步骤3: 查找并复制图像
    output_root = r"C:\Users\12977\Desktop\2\last_version\selected_dataset"
    result_dir = find_and_copy_images(samples_dict, class_column, output_root)

    print(f"\n处理完成! 结果已保存到: {result_dir}")
    print("目录结构:")
    for root, dirs, files in os.walk(result_dir):
        level = root.replace(result_dir, '').count(os.sep)
        indent = ' ' * 4 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = ' ' * 4 * (level + 1)
        for d in dirs[:3]:  # 只显示前3个子目录
            print(f"{subindent}{d}/")
        if level > 1:  # 在类别目录中显示文件
            for f in files[:3]:  # 只显示前3个文件
                print(f"{subindent}{f}")
            if len(files) > 3:
                print(f"{subindent}...共 {len(files)} 个文件")


if __name__ == "__main__":
    main()