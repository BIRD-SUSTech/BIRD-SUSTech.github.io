#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成"无广告"二维码：二维码内容直接就是网址本身，不经过任何短链或第三方服务。

用法：
    python tools/make_qr.py --url https://bird-lab.org/ --out images/qr/bird-lab-org

会生成三个文件：
    <out>.png        网页/屏幕用（约 800px）
    <out>-print.png  印刷用（约 2400px，300dpi 下约 20cm 宽）
    <out>.svg        矢量版（无限缩放，印刷最清晰）

可选参数：
    --ec M|H         纠错级别，默认 M（H 更耐污损但码更密）
    --border 4       四周留白模块数（标准建议 4，不要小于 2）
"""
import argparse
import pathlib

import qrcode
import qrcode.image.svg
from qrcode.constants import ERROR_CORRECT_H, ERROR_CORRECT_M

EC = {"M": ERROR_CORRECT_M, "H": ERROR_CORRECT_H}


def build(url, ec, border, box_size):
    qr = qrcode.QRCode(
        version=None,
        error_correction=EC[ec],
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)
    return qr


def main():
    ap = argparse.ArgumentParser(description="生成无广告二维码")
    ap.add_argument("--url", required=True, help="二维码内容（完整网址）")
    ap.add_argument("--out", required=True, help="输出路径前缀，如 images/qr/bird-lab-org")
    ap.add_argument("--ec", default="M", choices=["M", "H"], help="纠错级别，默认 M")
    ap.add_argument("--border", type=int, default=4, help="四周留白模块数，默认 4")
    args = ap.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    # 先用 box_size=1 试算模块总数，再按目标像素反推 box_size
    probe = build(args.url, args.ec, args.border, 1)
    modules = probe.modules_count + args.border * 2
    print(f"内容: {args.url}")
    print(f"版本: {probe.version}｜纠错: {args.ec}｜模块: {probe.modules_count}x{probe.modules_count}｜含留白: {modules}x{modules}")

    # 屏幕版：约 800px
    screen_box = max(1, 800 // modules)
    qr_screen = build(args.url, args.ec, args.border, screen_box)
    img = qr_screen.make_image(fill_color="black", back_color="white")
    img.save(f"{out}.png")
    print(f"已生成 {out}.png（{modules * screen_box}px）")

    # 印刷版：约 2400px
    print_box = max(1, 2400 // modules)
    qr_print = build(args.url, args.ec, args.border, print_box)
    img = qr_print.make_image(fill_color="black", back_color="white")
    img.save(f"{out}-print.png")
    print(f"已生成 {out}-print.png（{modules * print_box}px，300dpi 约 {modules * print_box / 300 * 2.54:.1f}cm）")

    # 矢量版
    qr_svg = build(args.url, args.ec, args.border, 10)
    svg = qr_svg.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    svg.save(f"{out}.svg")
    print(f"已生成 {out}.svg（矢量）")


if __name__ == "__main__":
    main()
