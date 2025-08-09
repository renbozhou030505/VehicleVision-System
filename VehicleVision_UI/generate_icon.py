# � VehicleVision_UI/generate_icon.py

import os
from PIL import Image, ImageDraw, ImageFilter
import math

def draw_rounded_rectangle(draw, xy, corner_radius, fill=None, outline=None):
    """ 绘制圆角矩形 """
    x1, y1, x2, y2 = xy
    draw.rectangle(
        (x1 + corner_radius, y1, x2 - corner_radius, y2),
        fill=fill,
        outline=outline
    )
    draw.rectangle(
        (x1, y1 + corner_radius, x2, y2 - corner_radius),
        fill=fill,
        outline=outline
    )
    draw.pieslice(
        (x1, y1, x1 + corner_radius * 2, y1 + corner_radius * 2),
        180, 270, fill=fill, outline=outline
    )
    draw.pieslice(
        (x2 - corner_radius * 2, y1, x2, y1 + corner_radius * 2),
        270, 360, fill=fill, outline=outline
    )
    draw.pieslice(
        (x1, y2 - corner_radius * 2, x1 + corner_radius * 2, y2),
        90, 180, fill=fill, outline=outline
    )
    draw.pieslice(
        (x2 - corner_radius * 2, y2 - corner_radius * 2, x2, y2),
        0, 90, fill=fill, outline=outline
    )

def create_gradient_background(width, height, start_color, end_color):
    """ 创建一个从左上到右下的线性渐变背景 """
    base = Image.new('RGB', (width, height), start_color)
    top = Image.new('RGB', (width, height), end_color)
    mask = Image.new('L', (width, height))
    mask_data = []
    for y in range(height):
        for x in range(width):
            mask_data.append(int(255 * (x + y) / (width + height)))
    mask.putdata(mask_data)
    base.paste(top, (0, 0), mask)
    return base

def generate_icon(size=256, output_path="assets/icon.png"):
    """
    生成一个美观的 VehicleVision 图标。
    """
    print(f"正在生成尺寸为 {size}x{size} 的图标...")

    # --- 1. 创建画布和背景 ---
    # 定义颜色
    BG_START = (40, 44, 52)      # 深邃的炭灰色
    BG_END = (45, 50, 60)        # 略亮的灰色
    PRIMARY_BLUE = (97, 175, 239) # 科技蓝
    ACCENT_ORANGE = (229, 192, 123) # 活力橙/金色
    SHADOW_COLOR = (0, 0, 0, 50) # 半透明阴影

    # 创建带渐变背景的图像
    img = create_gradient_background(size, size, BG_START, BG_END)
    draw = ImageDraw.Draw(img, 'RGBA')

    # --- 2. 绘制抽象的汽车前脸轮廓 (作为外框) ---
    padding = int(size * 0.1)
    car_x1 = padding
    car_y1 = int(size * 0.25)
    car_x2 = size - padding
    car_y2 = size - padding
    car_radius = int(size * 0.1)
    
    # 绘制阴影
    shadow_offset = int(size * 0.02)
    draw_rounded_rectangle(
        draw,
        (car_x1 + shadow_offset, car_y1 + shadow_offset, car_x2 + shadow_offset, car_y2 + shadow_offset),
        car_radius,
        fill=SHADOW_COLOR
    )

    # 绘制主体
    draw_rounded_rectangle(
        draw,
        (car_x1, car_y1, car_x2, car_y2),
        car_radius,
        fill=BG_END,
        outline=(60, 66, 78)
    )
    
    # 绘制车顶
    draw.polygon(
        [
            (car_x1 + car_radius * 1.5, car_y1),
            (car_x2 - car_radius * 1.5, car_y1),
            (car_x2 - car_radius * 2.5, car_y1 - int(size*0.08)),
            (car_x1 + car_radius * 2.5, car_y1 - int(size*0.08)),
        ],
        fill=BG_END
    )

    # --- 3. 绘制中间的 "眼睛/镜头" 核心元素 ---
    center_x, center_y = size // 2, size // 2
    eye_radius_outer = int(size * 0.25)
    eye_radius_inner = int(size * 0.15)
    pupil_radius = int(size * 0.08)

    # 绘制外圈光晕 (高斯模糊)
    glow_img = Image.new('RGBA', (size, size))
    glow_draw = ImageDraw.Draw(glow_img)
    glow_draw.ellipse(
        (
            center_x - eye_radius_outer, center_y - eye_radius_outer,
            center_x + eye_radius_outer, center_y + eye_radius_outer
        ),
        fill=PRIMARY_BLUE
    )
    glow_img = glow_img.filter(ImageFilter.GaussianBlur(radius=int(size * 0.05)))
    img.paste(glow_img, (0,0), glow_img)


    # 绘制镜头外环
    draw.ellipse(
        (
            center_x - eye_radius_outer, center_y - eye_radius_outer,
            center_x + eye_radius_outer, center_y + eye_radius_outer
        ),
        fill=BG_START,
        outline=PRIMARY_BLUE,
        width=int(size*0.015)
    )
    
    # 绘制镜头内环
    draw.ellipse(
        (
            center_x - eye_radius_inner, center_y - eye_radius_inner,
            center_x + eye_radius_inner, center_y + eye_radius_inner
        ),
        outline=ACCENT_ORANGE,
        width=int(size*0.01)
    )

    # 绘制瞳孔/镜头核心
    draw.ellipse(
        (
            center_x - pupil_radius, center_y - pupil_radius,
            center_x + pupil_radius, center_y + pupil_radius
        ),
        fill=PRIMARY_BLUE
    )

    # 绘制高光
    highlight_radius = int(pupil_radius * 0.3)
    draw.ellipse(
        (
            center_x - int(pupil_radius*0.6), center_y - int(pupil_radius*0.6),
            center_x - int(pupil_radius*0.6) + highlight_radius*2, center_y - int(pupil_radius*0.6) + highlight_radius*2
        ),
        fill=(255, 255, 255, 200)
    )

    # --- 4. 保存图像 ---
    # 确保 assets 文件夹存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # 保存为PNG格式
    img.save(output_path, "PNG")
    print(f"图标已成功保存到: {output_path}")


if __name__ == "__main__":
    # 您可以在这里指定想要生成的图标尺寸
    generate_icon(size=512)