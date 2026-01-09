import os
import time
import logging
import random
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from concurrent.futures import ThreadPoolExecutor, as_completed

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('sdss_fits_downloader')

# 配置下载目录
DOWNLOAD_DIR = r"E:\yolo datases\3805_5_fits"
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)
    logger.info(f"创建下载目录: {DOWNLOAD_DIR}")

# SDSS相关URL
BASE_URL = "https://dr16.sdss.org/sas/dr16/eboss/photoObj/frames/301/3805/5"

# 配置Chrome路径
CHROME_PATH = r"D:\chorme\chrome-win64\chrome.exe"
CHROMEDRIVER_PATH = r'A:\111\drivers\chromedriver.exe'

# 要下载的波段
BANDS = ['r']
# 起始和结束编号
START_ID = 11
END_ID = 134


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

    # 设置下载目录
    prefs = {
        "download.default_directory": DOWNLOAD_DIR,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "profile.default_content_settings.popups": 0,
        "safebrowsing.enabled": True,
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


def generate_fits_links():
    """生成FITS.bz2文件的下载链接，并过滤掉已存在的文件"""
    links = []
    skipped = 0
    logger.info("正在生成FITS.bz2文件的下载链接...")

    # 为每个波段生成链接
    for band in BANDS:
        for file_id in range(START_ID, END_ID + 1):
            # 格式化文件ID为4位数字
            file_id_str = f"{file_id:04d}"
            filename = f"frame-{band}-003805-5-{file_id_str}.fits.bz2"
            save_path = os.path.join(DOWNLOAD_DIR, filename)

            # 检查文件是否已存在
            if os.path.exists(save_path):
                skipped += 1
                continue  # 跳过已存在的文件

            url = f"{BASE_URL}/{filename}"
            links.append({
                "name": filename,
                "url": url,
                "band": band,
                "file_id": file_id
            })

    logger.info(f"已生成 {len(links)} 个需要下载的FITS.bz2文件链接")
    logger.info(f"跳过 {skipped} 个已存在的文件")
    logger.info(f"波段: {', '.join(BANDS)}, 文件ID范围: {START_ID} 到 {END_ID}")
    return links


def download_file(link_info, driver, download_dir):
    """下载单个FITS.bz2文件"""
    filename = link_info["name"]
    url = link_info["url"]
    logger.info(f"开始下载: {filename}")

    save_path = os.path.join(download_dir, filename)

    # 检查文件是否已存在
    if os.path.exists(save_path):
        file_size = os.path.getsize(save_path) / 1024
        logger.info(f"文件已存在: {filename} ({file_size:.1f} KB) - 跳过下载")
        return True

    try:
        # 保存当前窗口句柄（主窗口）
        main_window = driver.current_window_handle

        # 在新标签页中打开下载链接
        driver.execute_script(f"window.open('{url}');")
        driver.switch_to.window(driver.window_handles[-1])
        logger.info(f"在新标签页中打开下载链接: {filename}")

        # 等待下载开始 - 检查页面内容
        try:
            WebDriverWait(driver, 15).until(
                lambda d: "FITS" in d.title or "fits" in d.page_source.lower()
            )
            logger.info("下载页面已加载")
        except:
            logger.warning("页面加载超时，继续操作")

        # 关闭当前标签页
        driver.close()
        driver.switch_to.window(main_window)

        # 等待文件下载完成
        logger.info(f"等待文件下载完成: {filename}")
        start_time = time.time()
        timeout = 300  # 5分钟超时

        while True:
            # 检查文件是否已存在
            if os.path.exists(save_path):
                file_size = os.path.getsize(save_path) / 1024

                # 检查文件大小是否稳定
                time.sleep(0.1)
                new_size = os.path.getsize(save_path) / 1024

                if abs(file_size - new_size) < 1:  # 1KB变化阈值
                    logger.info(f"下载完成: {filename} ({file_size:.1f} KB)")
                    return True

            # 检查是否超时
            if time.time() - start_time > timeout:
                logger.warning(f"下载超时: {filename}")
                return False

            time.sleep(0.1)

    except Exception as e:
        logger.error(f"下载过程中出错: {filename} - {str(e)}")
        # 尝试恢复主窗口
        try:
            driver.switch_to.window(main_window)
        except:
            logger.error("无法恢复主窗口")
        return False


def sequential_download(links, driver, download_dir):
    """顺序下载多个文件"""
    logger.info("开始顺序下载FITS.bz2文件")
    success = 0
    failure = 0
    total = len(links)

    # 按波段和文件ID排序，使下载更有组织
    links.sort(key=lambda x: (x['band'], x['file_id']))

    for i, link in enumerate(links, 1):
        band = link["band"]
        file_id = link["file_id"]
        logger.info(f"开始下载第 {i}/{total} 个文件 (波段: {band}, ID: {file_id})")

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

        # 每10个文件报告一次进度
        if i % 10 == 0:
            logger.info(f"进度: {i}/{total} - 成功: {success}, 失败: {failure}")

    return success, failure


def main():
    """主函数"""
    logger.info("===== SDSS FITS.bz2文件自动下载器启动 =====")
    logger.info(f"目标URL: {BASE_URL}")
    logger.info(f"波段: {', '.join(BANDS)}, 文件ID范围: {START_ID} 到 {END_ID}")

    try:
        # 初始化浏览器
        driver = initialize_driver()

        # 生成文件链接
        fits_links = generate_fits_links()

        # 执行顺序下载
        start_time = time.time()
        success, failure = sequential_download(fits_links, driver, DOWNLOAD_DIR)

        # 统计结果
        elapsed_time = time.time() - start_time
        logger.info(f"下载完成! 成功: {success}, 失败: {failure}, 总计: {len(fits_links)}")
        logger.info(f"总耗时: {elapsed_time:.2f}秒 ({elapsed_time / 60:.2f}分钟)")
        logger.info(f"平均下载速度: {len(fits_links) / elapsed_time:.2f} 文件/秒")

        # 关闭浏览器
        driver.quit()
        logger.info("浏览器已关闭，程序结束")

        # 最终状态报告
        logger.info(f"下载的文件保存在: {DOWNLOAD_DIR}")
        logger.info("===== 程序执行完成 =====")

    except Exception as e:
        logger.error(f"程序发生严重错误: {str(e)}")
        logger.info("程序终止")


if __name__ == "__main__":
    main()