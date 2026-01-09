import os
import cv2
import numpy as np
import random
from tqdm import tqdm
from pathlib import Path
import gc
import pickle
from scipy.spatial import KDTree
from photutils.detection import DAOStarFinder
from photutils.background import Background2D, MedianBackground
import math

# 常量定义
MAX_OBJECT_LIBRARY_SIZE = 100000  # 最大天体库大小
GROUP_SIZE = 50  # 分组大小（像素）
OBJECT_LIBRARY_FILE = "object_library.pkl"  # 天体库保存文件名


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


def write_yolo_label(label_path, annotations, img_width, img_height):
    """将标注写入YOLO格式标签文件"""
    with open(label_path, 'w') as f:
        for ann in annotations:
            class_id = ann['class_id']
            x1, y1, x2, y2 = ann['bbox']

            # 计算中心点和宽高
            w = x2 - x1
            h = y2 - y1
            cx = x1 + w / 2.0
            cy = y1 + h / 2.0

            # 归一化
            cx /= img_width
            cy /= img_height
            w /= img_width
            h /= img_height

            # 确保在0~1范围内
            cx = max(0.0, min(1.0, cx))
            cy = max(0.0, min(1.0, cy))
            w = max(0.0, min(1.0, w))
            h = max(0.0, min(1.0, h))

            f.write(f"{class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")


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
            'orig_bbox': (x1, y1, x2, y2),
            'orig_size': (obj_img.shape[1], obj_img.shape[0])  # 保存原始尺寸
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


def filter_suitable_objects(obj):
    """
    判断一个天体对象是否适合用于填补
    标准：宽高比在0.5-2.0之间，且最小尺寸大于5像素
    """
    w, h = obj['orig_size']

    # 计算宽高比
    if min(w, h) == 0:
        return False
    aspect_ratio = max(w, h) / min(w, h)

    # 过滤条件
    if aspect_ratio <= 2.0 and min(w, h) > 5:
        return True
    return False


def calculate_diagonal_size(size):
    """计算尺寸的对角线长度"""
    w, h = size
    return math.sqrt(w ** 2 + h ** 2)


def build_object_library(input_path, output_path, dataset_types=['train']):
    """
    从整个数据集中构建天体库
    只从训练集中收集合适的天体对象
    返回包含天体库和索引结构的字典
    """
    # 确保输出目录存在
    os.makedirs(output_path, exist_ok=True)

    # 构建天体库文件路径
    lib_path = os.path.join(output_path, OBJECT_LIBRARY_FILE)

    # 检查是否已有保存的天体库
    if os.path.exists(lib_path):
        print(f"加载已有的天体库: {lib_path}")
        with open(lib_path, 'rb') as f:
            return pickle.load(f)

    object_library = []
    group_index = {}  # 分组索引 {group_key: [object_index]}
    kd_tree_data = []  # 用于构建KD树的数据 [(diagonal_size, group_key)]

    image_exts = ['.jpg', '.jpeg', '.png', '.tiff', '.fits']
    object_count = 0

    print("\n构建天体库...")

    for dataset_type in dataset_types:
        print(f"处理 {dataset_type} 数据集以收集天体...")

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

        # 处理每个图像以提取合适的天体
        for img_file in tqdm(image_files, desc=f"收集 {dataset_type} 天体"):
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

            # 提取对象
            extracted_objects, _ = extract_objects_and_create_mask(image, annotations)

            # 筛选合适的天体并添加到库中
            for obj in extracted_objects:
                if filter_suitable_objects(obj):
                    # 计算天体对角线尺寸
                    w, h = obj['orig_size']
                    diagonal = math.sqrt(w ** 2 + h ** 2)

                    # 计算分组键
                    group_key = int(diagonal // GROUP_SIZE) * GROUP_SIZE

                    # 添加到天体库
                    object_library.append({
                        'image': obj['image'].copy(),
                        'class_id': obj['class_id'],
                        'orig_size': (w, h),
                        'diagonal': diagonal,
                        'group_key': group_key
                    })

                    # 更新分组索引
                    if group_key not in group_index:
                        group_index[group_key] = []
                    group_index[group_key].append(len(object_library) - 1)

                    # 添加KD树数据
                    kd_tree_data.append([diagonal, group_key])

                    object_count += 1

                    # 检查是否达到最大限制
                    if object_count >= MAX_OBJECT_LIBRARY_SIZE:
                        print(f"达到最大天体库大小限制 ({MAX_OBJECT_LIBRARY_SIZE})，停止收集")
                        break

            # 检查是否达到最大限制
            if object_count >= MAX_OBJECT_LIBRARY_SIZE:
                break

            # 释放内存
            del image
            gc.collect()

        # 检查是否达到最大限制
        if object_count >= MAX_OBJECT_LIBRARY_SIZE:
            break

    print(f"天体库构建完成，共收集 {len(object_library)} 个合适的天体")
    print(f"创建了 {len(group_index)} 个尺寸分组")

    # 构建KD树加速搜索
    kd_tree = None
    if kd_tree_data:
        kd_tree = KDTree(kd_tree_data)
        print("KD树构建完成")
    else:
        print("警告：没有足够数据构建KD树")

    # 创建天体库字典
    object_library_dict = {
        'objects': object_library,
        'group_index': group_index,
        'kd_tree': kd_tree,
        'kd_tree_data': kd_tree_data
    }

    # 保存天体库
    try:
        with open(lib_path, 'wb') as f:
            pickle.dump(object_library_dict, f)
        print(f"天体库已保存到: {lib_path}")
    except Exception as e:
        print(f"保存天体库失败: {e}")

    return object_library_dict


def find_best_match_object(object_library_dict, target_size, tolerance=0.3):
    """
    在天体库中查找与目标尺寸最匹配的天体
    使用分组索引和KD树加速搜索
    """
    # 计算目标区域的对角线长度
    target_diag = calculate_diagonal_size(target_size)

    objects = object_library_dict['objects']
    group_index = object_library_dict['group_index']
    kd_tree = object_library_dict.get('kd_tree')

    # 如果没有KD树或天体库为空，返回None
    if not objects or not kd_tree:
        return None

    # 计算目标尺寸的分组键
    target_group_key = int(target_diag // GROUP_SIZE) * GROUP_SIZE

    # 收集候选天体
    candidates = []

    # 在邻近组中搜索
    neighbor_groups = [
        target_group_key - GROUP_SIZE,
        target_group_key,
        target_group_key + GROUP_SIZE
    ]

    for group_key in neighbor_groups:
        if group_key in group_index:
            for idx in group_index[group_key]:
                obj = objects[idx]
                obj_diag = obj['diagonal']

                # 确保天体尺寸小于目标尺寸
                if obj_diag > target_diag:
                    continue

                # 检查尺寸差异是否在容忍范围内
                size_diff = abs(obj_diag - target_diag) / target_diag
                if size_diff <= tolerance:
                    # 计算匹配得分（差异越小得分越高）
                    match_score = 1 - size_diff
                    candidates.append((obj, match_score))

    if not candidates:
        return None

    # 根据匹配得分排序（从高到低）
    candidates.sort(key=lambda x: x[1], reverse=True)

    # 返回前10%的最佳候选（避免总是选择最匹配的，保持一定随机性）
    top_candidates = candidates[:max(1, int(len(candidates) * 0.1))]
    return random.choice(top_candidates)[0]


def place_objects_from_library(image, clean_bg, unannotated_mask, object_library_dict, annotations, img_width,
                               img_height):
    """
    使用天体库中的天体填充未标注区域
    并更新标注信息
    """
    # 如果没有合适的天体对象，直接返回
    if not object_library_dict or not object_library_dict.get('objects'):
        print("警告：天体库为空，无法填充未标注区域")
        return clean_bg, annotations

    # 找到未标注区域的连通分量
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(unannotated_mask, 8, cv2.CV_32S)

    # 处理每个连通区域
    for i in range(1, num_labels):  # 跳过背景(0)
        x, y, w, h, area = stats[i]

        # 跳过太小的区域
        if area < 25 or w < 5 or h < 5:
            continue

        # 查找最佳匹配的天体（不缩放）
        target_size = (w, h)
        obj = find_best_match_object(object_library_dict, target_size)

        if obj is None:
            # 如果没有合适的天体，跳过该区域
            continue

        obj_img = obj['image']
        obj_class = obj['class_id']
        orig_w, orig_h = obj['orig_size']

        # 计算放置位置（在区域内随机位置）
        max_start_x = x + w - orig_w
        max_start_y = y + h - orig_h

        # 如果区域太小无法放置整个天体，跳过
        if max_start_x < x or max_start_y < y:
            continue

        # 随机位置，允许天体不完全贴合区域边界
        start_x = random.randint(x, max_start_x)
        start_y = random.randint(y, max_start_y)
        end_x = start_x + orig_w
        end_y = start_y + orig_h

        # 确保坐标在图像范围内
        start_x = max(0, start_x)
        start_y = max(0, start_y)
        end_x = min(img_width, end_x)
        end_y = min(img_height, end_y)

        # 计算实际放置的大小
        place_w = end_x - start_x
        place_h = end_y - start_y

        # 如果放置区域太小，跳过
        if place_w < 5 or place_h < 5:
            continue

        # 将天体放置到干净背景上
        if clean_bg.ndim == 3:
            # 彩色图像
            clean_bg[start_y:end_y, start_x:end_x] = obj_img[:place_h, :place_w]
        else:
            # 灰度图像
            if obj_img.ndim == 3:
                # 如果天体是彩色但背景是灰度，转换为灰度
                obj_img_gray = cv2.cvtColor(obj_img[:place_h, :place_w], cv2.COLOR_BGR2GRAY)
                clean_bg[start_y:end_y, start_x:end_x] = obj_img_gray
            else:
                clean_bg[start_y:end_y, start_x:end_x] = obj_img[:place_h, :place_w]

        # 添加到标注列表
        annotations.append({
            'class_id': obj_class,
            'bbox': (start_x, start_y, end_x, end_y)
        })

    return clean_bg, annotations


def process_dataset(input_path, output_path, object_library_dict, dataset_types=['train', 'val', 'test']):
    """
    处理整个数据集，使用天体库填充未标注区域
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

            # 使用天体库填充未标注区域并更新标注
            clean_bg, annotations = place_objects_from_library(
                image, clean_bg, unannotated_mask, object_library_dict,
                annotations, img_width, img_height
            )

            # 保存修复后的背景
            bg_output_path = os.path.join(output_images_dir, f"{img_name}{img_ext}")
            cv2.imwrite(bg_output_path, clean_bg)

            # 保存更新后的标签文件
            output_label_path = os.path.join(output_labels_dir, f"{img_name}.txt")
            write_yolo_label(output_label_path, annotations, img_width, img_height)

            # 手动垃圾回收，释放内存
            del image, clean_bg, extracted_objects, unannotated_mask
            gc.collect()

        print(f"完成处理 {dataset_type} 数据集，保存到: {output_images_dir}")


if __name__ == "__main__":
    # 设置路径
    input_path = r"E:\yolo datases\crop_512\1"  # 包含images和labels子文件夹的路径
    output_path = r"E:\yolo datases\crop_512\clean_backgrounds"  # 输出文件夹

    # 确保输出目录存在
    Path(output_path).mkdir(parents=True, exist_ok=True)

    # 确保输入路径存在
    if not os.path.exists(input_path):
        print(f"错误：输入路径不存在 - {input_path}")
    else:
        # 第一步：构建天体库（只从训练集）
        object_library_dict = build_object_library(
            input_path,
            output_path,
            dataset_types=['train']
        )

        # 第二步：处理所有数据集
        process_dataset(
            input_path=input_path,
            output_path=output_path,
            object_library_dict=object_library_dict,
            dataset_types=['train', 'val', 'test']  # 处理所有三种数据集
        )
        print("处理完成！所有数据集已处理并复制到新位置。")