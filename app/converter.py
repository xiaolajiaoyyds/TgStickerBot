"""
Lottie `.tgs` to image conversion logic - 修复版（支持 PNG 中间帧提取）
"""

import os
import glob
import shutil
import subprocess
from lottie import parsers
from loguru import logger
from typing import Optional


def tgs_convert(
    tgs_path: str,
    target_path: str,
    width: Optional[int] = None,
    height: Optional[int] = None,
    fps: int = 60,
    quality: int = 100,
    script_path: str = None,
) -> None:
    """
    Convert a `.tgs` file to a specified image format using an external shell script.

    For PNG format: extracts the middle frame from the animation sequence.

    :param tgs_path: Path to the source `.tgs` file.
    :param target_path: Path for the output image file.
    :param width: Desired width of the output (defaults to original width).
    :param height: Desired height of the output (defaults to original height).
    :param fps: Frame rate to use.
    :param quality: Output quality (percentage).
    :param script_path: Path to the conversion script (e.g., `lottie_to_gif.sh`).
    :raises subprocess.CalledProcessError: If the conversion script fails.
    """
    animation = parsers.tgs.parse_tgs(tgs_path)
    if fps:
        animation.frame_rate = fps

    if width is None:
        width = animation.width
    if height is None:
        height = animation.height

    # 检查是否是 PNG 格式（需要特殊处理）
    is_png = target_path.lower().endswith(".png")

    if is_png:
        # PNG 格式：先生成帧序列，然后取中间帧
        _convert_to_png_middle_frame(
            tgs_path=tgs_path,
            target_path=target_path,
            width=width,
            height=height,
            fps=fps,
            quality=quality,
            script_path=script_path,
        )
    else:
        # 其他格式：直接调用脚本
        cmd = [
            "bash",
            script_path,
            "--output",
            str(target_path),
            "--height",
            str(height),
            "--width",
            str(width),
            "--fps",
            str(fps),
            "--quality",
            str(max(1, min(quality, 100))),
            tgs_path,
        ]
        logger.info(f"Running conversion command: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)


def _convert_to_png_middle_frame(
    tgs_path: str,
    target_path: str,
    width: int,
    height: int,
    fps: int,
    quality: int,
    script_path: str,
) -> None:
    """
    Convert TGS to PNG by extracting the middle frame.
    The lottie_to_png script generates a directory of PNG frames.
    We select the middle frame and copy it to the target path.
    """
    import random

    # 脚本会把帧序列目录移动到 --output 指定的路径
    # 所以我们不能预先创建这个目录，只指定路径即可
    tmp_dir = f"{target_path}.{random.randint(10000, 99999)}.frames"

    # 确保目录不存在（脚本会通过 mv 创建它）
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir, ignore_errors=True)

    try:
        # 调用脚本生成帧序列到临时目录
        cmd = [
            "bash",
            script_path,
            "--output",
            tmp_dir,
            "--height",
            str(height),
            "--width",
            str(width),
            "--fps",
            str(fps),
            "--quality",
            str(max(1, min(quality, 100))),
            tgs_path,
        ]
        logger.info(f"Running PNG frame extraction: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        logger.info(f"Script stdout: {result.stdout}")
        if result.stderr:
            logger.warning(f"Script stderr: {result.stderr}")

        # 检查目录是否存在
        if not os.path.exists(tmp_dir):
            logger.error(f"Output directory not created: {tmp_dir}")
            raise FileNotFoundError(
                f"Script did not create output directory: {tmp_dir}"
            )

        # 列出目录内容用于调试
        dir_contents = os.listdir(tmp_dir) if os.path.isdir(tmp_dir) else []
        logger.info(f"Directory contents: {dir_contents[:10]}...")  # 只显示前10个

        # 查找生成的 PNG 帧文件
        png_files = sorted(glob.glob(os.path.join(tmp_dir, "*.png")))

        if not png_files:
            # 可能帧在子目录里
            png_files = sorted(
                glob.glob(os.path.join(tmp_dir, "**", "*.png"), recursive=True)
            )

        if not png_files:
            logger.error(
                f"No PNG frames generated in {tmp_dir}, contents: {dir_contents}"
            )
            raise FileNotFoundError(f"No PNG frames found after conversion")

        # 取中间帧
        middle_index = len(png_files) // 2
        middle_frame = png_files[middle_index]

        logger.info(
            f"Found {len(png_files)} frames, selecting middle frame [{middle_index}]: {middle_frame}"
        )

        # 复制中间帧到目标路径
        shutil.copy2(middle_frame, target_path)
        logger.info(f"Copied middle frame to {target_path}")

    finally:
        # 清理临时目录
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)
