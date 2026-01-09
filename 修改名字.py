import os
import shutil


def rename_files_in_directory(directory):
    """
    重命名目录中的文件，删除文件名开头的"clean_"前缀
    """
    # 遍历目录中的所有文件
    for filename in os.listdir(directory):
        # 检查文件名是否以"clean_"开头
        if filename.startswith("clean_"):
            # 构造新文件名（删除开头的"clean_"）
            new_filename = filename[len("clean_"):]

            # 原始文件完整路径
            old_path = os.path.join(directory, filename)
            # 新文件完整路径
            new_path = os.path.join(directory, new_filename)

            # 重命名文件
            shutil.move(old_path, new_path)
            print(f"已重命名: {filename} -> {new_filename}")
        else:
            # 如果文件名不是以"clean_"开头，跳过
            print(f"跳过: {filename} (不以'clean_'开头)")


if __name__ == "__main__":
    # 设置要处理的目录路径
    directory_path = r"E:\yolo datases\crop_512\clean_backgrounds\clean_backgrounds"

    # 确保目录存在
    if not os.path.exists(directory_path):
        print(f"错误：目录不存在 - {directory_path}")
    else:
        print(f"开始处理目录: {directory_path}")
        rename_files_in_directory(directory_path)
        print("处理完成！")