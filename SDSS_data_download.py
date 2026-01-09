import os
import time
import logging
import random
import pyautogui
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from concurrent.futures import ThreadPoolExecutor, as_completed

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('auto_downloader')

# 配置下载目录
DOWNLOAD_DIR = r"E:\yolo datases\3805_6_fig"
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)
    logger.info(f"创建下载目录: {DOWNLOAD_DIR}")

# SDSS相关URL
BASE_URL = "https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/3805/6"

# 配置Chrome路径

CHROME_PATH = r"D:\chorme\chrome-win64\chrome.exe"
CHROMEDRIVER_PATH = r'A:\111\drivers\chromedriver.exe'


def initialize_driver():
    """初始化Chrome浏览器驱动"""
    options = Options()

    # 设置Chrome浏览器可执行文件路径
    if os.path.exists(CHROME_PATH):
        options.binary_location = CHROME_PATH
        logger.info(f"已配置Chrome路径: {CHROME_PATH}")
    else:
        logger.warning("未找到Chrome浏览器，将尝试使用默认路径")

    options.add_argument("--start-maximized")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-notifications")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)

    # 禁用自动下载
    prefs = {
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "profile.default_content_settings.popups": 0,
    }
    options.add_experimental_option("prefs", prefs)

    # 配置ChromeDriver路径
    if not os.path.exists(CHROMEDRIVER_PATH):
        logger.error(f"未找到ChromeDriver: {CHROMEDRIVER_PATH}")
        raise FileNotFoundError(f"ChromeDriver not found at {CHROMEDRIVER_PATH}")

    service = Service(executable_path=CHROMEDRIVER_PATH)

    try:
        driver = webdriver.Chrome(service=service, options=options)
        logger.info("ChromeDriver初始化成功")
        return driver
    except Exception as e:
        logger.error(f"ChromeDriver初始化失败: {str(e)}")
        raise


def generate_image_links():
    """生成前193张图片的下载链接"""
    links = []
    logger.info("正在生成前193张图片的下载链接...")

    # 图片URL格式: https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/3704/2/frame-irg-003704-g2-0001.jpg
    for i in range(11, 135):  # 1到193
        # 格式化图片编号为4位数字
        image_number = f"{i:04d}"
        filename = f"frame-irg-003805-6-{image_number}.jpg"
        url = f"{BASE_URL}/{filename}"
        links.append({"name": filename, "url": url})

    logger.info(f"已生成 {len(links)} 个图片链接")
    return links


def download_file(link_info, driver, download_dir):
    """下载单个文件 - 使用图片另存为方式"""
    filename = link_info["name"]
    logger.info(f"开始下载: {filename}")

    try:
        # 保存当前窗口句柄（主窗口）
        main_window = driver.current_window_handle

        # 在新标签页中打开图片
        driver.execute_script("window.open('');")
        driver.switch_to.window(driver.window_handles[-1])
        driver.get(link_info["url"])
        logger.info(f"在新标签页中打开: {filename}")

        # 增加图片加载等待时间


        # 等待图片加载 - 使用更长的超时时间
        try:
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.TAG_NAME, 'img'))
            )
            logger.info("图片加载完成")
        except:
            logger.warning("图片加载超时，继续操作")

        # 添加额外等待时间确保图片完全加载


        # 找到图片元素
        img = driver.find_element(By.TAG_NAME, 'img')

        # 确保图片在视图中
        driver.execute_script("arguments[0].scrollIntoView();", img)


        # 创建ActionChains对象执行右键菜单操作
        actions = ActionChains(driver)

        # 右键点击图片打开上下文菜单
        actions.move_to_element(img).context_click().perform()
        logger.info("已执行右键点击操作")


        # 发送键盘按键选择"图片另存为"
        pyautogui.press('down', presses=2)  # 移动到"图片另存为"选项

        pyautogui.press('enter')
        logger.info("已选择'图片另存为'")


        # 处理保存对话框 - 输入完整路径
        save_path = os.path.join(download_dir, filename)

        # 输入完整路径并保存
        pyautogui.write(save_path)
        time.sleep(1.0)  # 确保路径输入完成
        pyautogui.press('enter')
        logger.info(f"已输入保存路径: {save_path}")




        # 关闭当前标签页
        driver.close()
        driver.switch_to.window(main_window)

        # 检查文件是否保存成功
        if os.path.exists(save_path):
            file_size = os.path.getsize(save_path) / 1024
            logger.info(f"下载完成: {filename} ({file_size:.1f} KB)")
            return True
        else:
            logger.warning(f"未检测到保存的文件: {filename}")
            return False

    except Exception as e:
        logger.error(f"下载过程中出错: {filename} - {str(e)}")
        # 尝试恢复主窗口
        try:
            driver.switch_to.window(main_window)
        except:
            logger.error("无法恢复主窗口")
        return False


def sequential_download(links, driver, download_dir):
    """顺序下载多个文件 - 避免并行问题"""
    logger.info("开始顺序下载图片")
    success = 0
    failure = 0

    for i, link in enumerate(links, 1):
        logger.info(f"开始下载第 {i}/{len(links)} 张图片")

        # 在每次下载前增加随机延迟
        delay = random.uniform(1.0, 3.0)
        logger.info(f"下载前延迟 {delay:.2f}秒")
        time.sleep(delay)

        if download_file(link, driver, download_dir):
            success += 1
        else:
            failure += 1

        # 在每次下载后增加随机延迟
        delay = random.uniform(2.0, 5.0)
        logger.info(f"下载后延迟 {delay:.2f}秒")
        time.sleep(delay)

    return success, failure


def main():
    """主函数"""
    logger.info("===== SDSS图片自动下载器启动 =====")
    logger.info(f"目标URL: {BASE_URL}")
    logger.info("仅下载前193张图片")

    try:
        # 初始化浏览器
        driver = initialize_driver()

        # 生成图片链接
        image_links = generate_image_links()

        # 执行顺序下载
        start_time = time.time()
        success, failure = sequential_download(image_links, driver, DOWNLOAD_DIR)

        # 统计结果
        elapsed_time = time.time() - start_time
        logger.info(f"下载完成! 成功: {success}, 失败: {failure}, 总计: {len(image_links)}")
        logger.info(f"总耗时: {elapsed_time:.2f}秒 ({elapsed_time / 60:.2f}分钟)")
        logger.info(f"平均下载速度: {len(image_links) / elapsed_time:.2f} 图片/秒")

        # 关闭浏览器
        driver.quit()
        logger.info("浏览器已关闭，程序结束")

    except Exception as e:
        logger.error(f"程序发生严重错误: {str(e)}")
        logger.info("程序终止")


if __name__ == "__main__":
    main()



#
#
# import os
# import time
# import logging
# import random
# import pyautogui
# from datetime import datetime
# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.chrome.service import Service
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.webdriver.common.action_chains import ActionChains
#
# # 配置日志
# logging.basicConfig(
#     level=logging.INFO,
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
#     datefmt='%Y-%m-%d %H:%M:%S'
# )
# logger = logging.getLogger('sdss_auto_downloader')
#
# # 配置下载目录
# BASE_DOWNLOAD_DIR = 'E:\\yolo_datasets'
# if not os.path.exists(BASE_DOWNLOAD_DIR):
#     os.makedirs(BASE_DOWNLOAD_DIR)
#     logger.info(f"创建基础下载目录: {BASE_DOWNLOAD_DIR}")
#
# # 配置Chrome路径
# CHROME_PATH = r"D:\chorme\chrome-win64\chrome.exe"
# CHROMEDRIVER_PATH = r'C:\Users\12977\Desktop\111\drivers\chromedriver.exe'
#
# # 要下载的波段
# BANDS = ['g', 'r', 'i']
# # 起始和结束编号
# START_ID = 11
# END_ID = 214
#
# # 要下载的目录
# FITS_DIRS = ['3804/1', '3804/2', '3804/3']
# IMAGE_DIRS = ['3804/1', '3804/2', '3804/3']
#
#
# def initialize_driver(download_dir):
#     """初始化Chrome浏览器驱动"""
#     options = Options()
#
#     # 设置Chrome浏览器可执行文件路径
#     if os.path.exists(CHROME_PATH):
#         options.binary_location = CHROME_PATH
#         logger.info(f"已配置Chrome路径: {CHROME_PATH}")
#     else:
#         logger.warning("未找到Chrome浏览器，将尝试使用默认路径")
#
#     options.add_argument("--start-maximized")
#     options.add_argument("--disable-infobars")
#     options.add_argument("--disable-extensions")
#     options.add_argument("--disable-notifications")
#     options.add_experimental_option("excludeSwitches", ["enable-automation"])
#     options.add_experimental_option('useAutomationExtension', False)
#
#     # 设置下载目录
#     prefs = {
#         "download.default_directory": download_dir,
#         "download.prompt_for_download": False,
#         "download.directory_upgrade": True,
#         "profile.default_content_settings.popups": 0,
#         "safebrowsing.enabled": True,
#     }
#     options.add_experimental_option("prefs", prefs)
#
#     # 配置ChromeDriver路径
#     if not os.path.exists(CHROMEDRIVER_PATH):
#         logger.error(f"未找到ChromeDriver: {CHROMEDRIVER_PATH}")
#         raise FileNotFoundError(f"ChromeDriver not found at {CHROMEDRIVER_PATH}")
#
#     service = Service(executable_path=CHROMEDRIVER_PATH)
#
#     try:
#         driver = webdriver.Chrome(service=service, options=options)
#         logger.info("ChromeDriver初始化成功")
#         return driver
#     except Exception as e:
#         logger.error(f"ChromeDriver初始化失败: {str(e)}")
#         raise
#
#
# def generate_fits_links(dir_path):
#     """生成FITS.bz2文件的下载链接，并过滤掉已存在的文件"""
#     links = []
#     skipped = 0
#     base_url = f"https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/{dir_path}"
#     download_dir = os.path.join(BASE_DOWNLOAD_DIR, f"galaxy{dir_path.replace('/', '_')}")
#
#     if not os.path.exists(download_dir):
#         os.makedirs(download_dir)
#         logger.info(f"创建FITS下载目录: {download_dir}")
#
#     logger.info(f"正在为目录 {dir_path} 生成FITS.bz2文件的下载链接...")
#
#     # 为每个波段生成链接
#     for band in BANDS:
#         for file_id in range(START_ID, END_ID + 1):
#             # 格式化文件ID为4位数字
#             file_id_str = f"{file_id:04d}"
#             # 修改文件名格式以匹配目录结构
#             filename = f"frame-{band}-00{dir_path.split('/')[0]}-{dir_path.split('/')[1]}-{file_id_str}.fits.bz2"
#             save_path = os.path.join(download_dir, filename)
#
#             # 检查文件是否已存在
#             if os.path.exists(save_path):
#                 skipped += 1
#                 continue  # 跳过已存在的文件
#
#             url = f"{base_url}/{filename}"
#             links.append({
#                 "name": filename,
#                 "url": url,
#                 "band": band,
#                 "file_id": file_id,
#                 "save_path": save_path,
#                 "download_dir": download_dir
#             })
#
#     logger.info(f"已生成 {len(links)} 个需要下载的FITS.bz2文件链接")
#     logger.info(f"跳过 {skipped} 个已存在的文件")
#     logger.info(f"波段: {', '.join(BANDS)}, 文件ID范围: {START_ID} 到 {END_ID}")
#     return links
#
#
# def download_fits_file(link_info, driver):
#     """下载单个FITS.bz2文件"""
#     filename = link_info["name"]
#     url = link_info["url"]
#     save_path = link_info["save_path"]
#     logger.info(f"开始下载FITS文件: {filename}")
#
#     # 检查文件是否已存在
#     if os.path.exists(save_path):
#         file_size = os.path.getsize(save_path) / 1024
#         logger.info(f"文件已存在: {filename} ({file_size:.1f} KB) - 跳过下载")
#         return True
#
#     try:
#         # 保存当前窗口句柄（主窗口）
#         main_window = driver.current_window_handle
#
#         # 在新标签页中打开下载链接
#         driver.execute_script(f"window.open('{url}');")
#         driver.switch_to.window(driver.window_handles[-1])
#         logger.info(f"在新标签页中打开下载链接: {filename}")
#
#         # 等待下载开始 - 检查页面内容
#         try:
#             WebDriverWait(driver, 15).until(
#                 lambda d: "FITS" in d.title or "fits" in d.page_source.lower()
#             )
#             logger.info("下载页面已加载")
#         except:
#             logger.warning("页面加载超时，继续操作")
#
#         # 关闭当前标签页
#         driver.close()
#         driver.switch_to.window(main_window)
#
#         # 等待文件下载完成
#         logger.info(f"等待文件下载完成: {filename}")
#         start_time = time.time()
#         timeout = 300  # 5分钟超时
#
#         while True:
#             # 检查文件是否已存在
#             if os.path.exists(save_path):
#                 file_size = os.path.getsize(save_path) / 1024
#
#                 # 检查文件大小是否稳定
#                 time.sleep(0.1)
#                 new_size = os.path.getsize(save_path) / 1024
#
#                 if abs(file_size - new_size) < 1:  # 1KB变化阈值
#                     logger.info(f"下载完成: {filename} ({file_size:.1f} KB)")
#                     return True
#
#             # 检查是否超时
#             if time.time() - start_time > timeout:
#                 logger.warning(f"下载超时: {filename}")
#                 return False
#
#             time.sleep(0.1)
#
#     except Exception as e:
#         logger.error(f"下载过程中出错: {filename} - {str(e)}")
#         # 尝试恢复主窗口
#         try:
#             driver.switch_to.window(main_window)
#         except:
#             logger.error("无法恢复主窗口")
#         return False
#
#
# def sequential_fits_download(links, driver):
#     """顺序下载多个FITS文件"""
#     logger.info("开始顺序下载FITS.bz2文件")
#     success = 0
#     failure = 0
#     total = len(links)
#
#     # 按波段和文件ID排序，使下载更有组织
#     links.sort(key=lambda x: (x['band'], x['file_id']))
#
#     for i, link in enumerate(links, 1):
#         band = link["band"]
#         file_id = link["file_id"]
#         logger.info(f"开始下载第 {i}/{total} 个文件 (波段: {band}, ID: {file_id})")
#
#         # 在每次下载前增加随机延迟
#         delay = random.uniform(1.0, 3.0)
#         logger.info(f"下载前延迟 {delay:.2f}秒")
#         time.sleep(delay)
#
#         if download_fits_file(link, driver):
#             success += 1
#         else:
#             failure += 1
#
#         # 在每次下载后增加随机延迟
#         delay = random.uniform(2.0, 5.0)
#         logger.info(f"下载后延迟 {delay:.2f}秒")
#         time.sleep(delay)
#
#         # 每10个文件报告一次进度
#         if i % 10 == 0:
#             logger.info(f"进度: {i}/{total} - 成功: {success}, 失败: {failure}")
#
#     return success, failure
#
#
# def generate_image_links(dir_path):
#     """生成图片的下载链接"""
#     links = []
#     base_url = f"https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/{dir_path}"
#     download_dir = os.path.join(BASE_DOWNLOAD_DIR, f"galaxy{dir_path.replace('/', '_')}")
#
#     if not os.path.exists(download_dir):
#         os.makedirs(download_dir)
#         logger.info(f"创建图片下载目录: {download_dir}")
#
#     logger.info(f"正在为目录 {dir_path} 生成图片下载链接...")
#
#     # 图片URL格式: https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/3804/1/frame-irg-003804-1-0001.jpg
#     for i in range(START_ID, END_ID + 1):  # 使用相同的ID范围
#         # 格式化图片编号为4位数字
#         image_number = f"{i:04d}"
#         # 修改文件名格式以匹配目录结构
#         filename = f"frame-irg-00{dir_path.split('/')[0]}-{dir_path.split('/')[1]}-{image_number}.jpg"
#         save_path = os.path.join(download_dir, filename)
#         url = f"{base_url}/{filename}"
#
#         # 检查文件是否已存在
#         if os.path.exists(save_path):
#             continue
#
#         links.append({
#             "name": filename,
#             "url": url,
#             "save_path": save_path,
#             "download_dir": download_dir
#         })
#
#     logger.info(f"已生成 {len(links)} 个图片链接")
#     return links
#
#
# def download_image_file(link_info, driver):
#     """下载单个图片文件 - 使用图片另存为方式"""
#     filename = link_info["name"]
#     save_path = link_info["save_path"]
#     logger.info(f"开始下载图片: {filename}")
#
#     # 检查文件是否已存在
#     if os.path.exists(save_path):
#         file_size = os.path.getsize(save_path) / 1024
#         logger.info(f"图片已存在: {filename} ({file_size:.1f} KB) - 跳过下载")
#         return True
#
#     try:
#         # 保存当前窗口句柄（主窗口）
#         main_window = driver.current_window_handle
#
#         # 在新标签页中打开图片
#         driver.execute_script("window.open('');")
#         driver.switch_to.window(driver.window_handles[-1])
#         driver.get(link_info["url"])
#         logger.info(f"在新标签页中打开: {filename}")
#
#         # 等待图片加载 - 使用更长的超时时间
#         try:
#             WebDriverWait(driver, 30).until(
#                 EC.presence_of_element_located((By.TAG_NAME, 'img'))
#             )
#             logger.info("图片加载完成")
#         except:
#             logger.warning("图片加载超时，继续操作")
#
#         # 添加额外等待时间确保图片完全加载
#         time.sleep(2)
#
#         # 找到图片元素
#         img = driver.find_element(By.TAG_NAME, 'img')
#
#         # 确保图片在视图中
#         driver.execute_script("arguments[0].scrollIntoView();", img)
#
#         # 创建ActionChains对象执行右键菜单操作
#         actions = ActionChains(driver)
#
#         # 右键点击图片打开上下文菜单
#         actions.move_to_element(img).context_click().perform()
#         logger.info("已执行右键点击操作")
#
#         # 发送键盘按键选择"图片另存为"
#         time.sleep(1)  # 等待菜单出现
#         pyautogui.press('down', presses=2)  # 移动到"图片另存为"选项
#         pyautogui.press('enter')
#         logger.info("已选择'图片另存为'")
#
#         # 等待保存对话框出现
#         time.sleep(2)
#
#         # 输入完整路径并保存
#         pyautogui.write(save_path)
#         time.sleep(1.0)  # 确保路径输入完成
#         pyautogui.press('enter')
#         logger.info(f"已输入保存路径: {save_path}")
#
#         # 等待文件保存
#         time.sleep(3)
#
#         # 关闭当前标签页
#         driver.close()
#         driver.switch_to.window(main_window)
#
#         # 检查文件是否保存成功
#         if os.path.exists(save_path):
#             file_size = os.path.getsize(save_path) / 1024
#             logger.info(f"下载完成: {filename} ({file_size:.1f} KB)")
#             return True
#         else:
#             logger.warning(f"未检测到保存的文件: {filename}")
#             return False
#
#     except Exception as e:
#         logger.error(f"下载过程中出错: {filename} - {str(e)}")
#         # 尝试恢复主窗口
#         try:
#             driver.switch_to.window(main_window)
#         except:
#             logger.error("无法恢复主窗口")
#         return False
#
#
# def sequential_image_download(links, driver):
#     """顺序下载多个图片文件"""
#     logger.info("开始顺序下载图片")
#     success = 0
#     failure = 0
#     total = len(links)
#
#     for i, link in enumerate(links, 1):
#         logger.info(f"开始下载第 {i}/{total} 张图片")
#
#         # 在每次下载前增加随机延迟
#         delay = random.uniform(1.0, 3.0)
#         logger.info(f"下载前延迟 {delay:.2f}秒")
#         time.sleep(delay)
#
#         if download_image_file(link, driver):
#             success += 1
#         else:
#             failure += 1
#
#         # 在每次下载后增加随机延迟
#         delay = random.uniform(2.0, 5.0)
#         logger.info(f"下载后延迟 {delay:.2f}秒")
#         time.sleep(delay)
#
#         # 每10个文件报告一次进度
#         if i % 10 == 0:
#             logger.info(f"进度: {i}/{total} - 成功: {success}, 失败: {failure}")
#
#     return success, failure
#
#
# def download_fits_data():
#     """下载FITS.bz2数据"""
#     logger.info("===== 开始下载FITS.bz2数据 =====")
#
#     total_success = 0
#     total_failure = 0
#     total_files = 0
#
#     for dir_path in FITS_DIRS:
#         logger.info(f"处理目录: {dir_path}")
#
#         # 为每个目录创建单独的下载目录
#         download_dir = os.path.join(BASE_DOWNLOAD_DIR, f"galaxy{dir_path.replace('/', '_')}")
#         driver = initialize_driver(download_dir)
#
#         try:
#             # 生成文件链接
#             fits_links = generate_fits_links(dir_path)
#             total_files += len(fits_links)
#
#             # 执行顺序下载
#             start_time = time.time()
#             success, failure = sequential_fits_download(fits_links, driver)
#             total_success += success
#             total_failure += failure
#
#             # 统计结果
#             elapsed_time = time.time() - start_time
#             logger.info(f"目录 {dir_path} 下载完成! 成功: {success}, 失败: {failure}, 总计: {len(fits_links)}")
#             logger.info(f"耗时: {elapsed_time:.2f}秒 ({elapsed_time / 60:.2f}分钟)")
#         except Exception as e:
#             logger.error(f"处理目录 {dir_path} 时出错: {str(e)}")
#         finally:
#             # 关闭浏览器
#             driver.quit()
#             logger.info(f"关闭浏览器 - 目录 {dir_path} 处理完成")
#             # 目录间延迟
#             time.sleep(5)
#
#     logger.info("===== FITS.bz2数据下载完成 =====")
#     logger.info(f"总成功: {total_success}, 总失败: {total_failure}, 总文件数: {total_files}")
#     return total_success, total_failure
#
#
# def download_image_data():
#     """下载图片数据"""
#     logger.info("===== 开始下载图片数据 =====")
#
#     total_success = 0
#     total_failure = 0
#     total_files = 0
#
#     for dir_path in IMAGE_DIRS:
#         logger.info(f"处理目录: {dir_path}")
#
#         # 为每个目录创建单独的下载目录
#         download_dir = os.path.join(BASE_DOWNLOAD_DIR, f"galaxy{dir_path.replace('/', '_')}")
#         driver = initialize_driver(download_dir)
#
#         try:
#             # 生成图片链接
#             image_links = generate_image_links(dir_path)
#             total_files += len(image_links)
#
#             # 执行顺序下载
#             start_time = time.time()
#             success, failure = sequential_image_download(image_links, driver)
#             total_success += success
#             total_failure += failure
#
#             # 统计结果
#             elapsed_time = time.time() - start_time
#             logger.info(f"目录 {dir_path} 下载完成! 成功: {success}, 失败: {failure}, 总计: {len(image_links)}")
#             logger.info(f"耗时: {elapsed_time:.2f}秒 ({elapsed_time / 60:.2f}分钟)")
#         except Exception as e:
#             logger.error(f"处理目录 {dir_path} 时出错: {str(e)}")
#         finally:
#             # 关闭浏览器
#             driver.quit()
#             logger.info(f"关闭浏览器 - 目录 {dir_path} 处理完成")
#             # 目录间延迟
#             time.sleep(5)
#
#     logger.info("===== 图片数据下载完成 =====")
#     logger.info(f"总成功: {total_success}, 总失败: {total_failure}, 总图片数: {total_files}")
#     return total_success, total_failure
#
#
# def main():
#     """主程序入口"""
#     logger.info("===== SDSS 自动下载程序启动 =====")
#     logger.info(f"基础下载目录: {BASE_DOWNLOAD_DIR}")
#     logger.info(f"波段: {', '.join(BANDS)}")
#     logger.info(f"文件ID范围: {START_ID} 到 {END_ID}")
#     logger.info(f"FITS目录: {', '.join(FITS_DIRS)}")
#     logger.info(f"图片目录: {', '.join(IMAGE_DIRS)}")
#
#     # 下载FITS数据
#     fits_success, fits_failure = download_fits_data()
#
#     # 下载图片数据
#     image_success, image_failure = download_image_data()
#
#     logger.info("===== 所有下载任务完成 =====")
#     logger.info(f"FITS文件: 成功 {fits_success}, 失败 {fits_failure}")
#     logger.info(f"图片文件: 成功 {image_success}, 失败 {image_failure}")
#     logger.info(
#         f"总成功率: {(fits_success + image_success) / (fits_success + fits_failure + image_success + image_failure) * 100:.2f}%")
#
#
# if __name__ == "__main__":
#     main()