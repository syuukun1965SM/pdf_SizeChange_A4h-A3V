#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
ページサイズ混在PDFに対応：
- 通常ページ：左に元ページを無変更で配置し、右に空白A4縦を追加して「新ページ」を作る（変換）
- 除外ページ：変換せず、元ページを「一切変更なく」そのまま出力PDFにコピーする（出力から除外しない）

使い方：
  python merge_blank_a4_right_mixed_keep_excluded.py input.pdf output.pdf --exclude "1,3,5-8" --verbose --upright

除外指定：
  --exclude "1,3,5-8,12"   （1始まり、カンマ区切り、範囲OK）
  --exclude-file exclude.txt  （1行に1指定、#でコメント可）
"""

import argparse
import sys
import pymupdf as fitz  # PyMuPDF


def parse_args():
    p = argparse.ArgumentParser(description="右に空白A4追加（混在OK）＋除外ページは無変更でコピー")
    p.add_argument("input", help="入力PDF（ページサイズ混在OK）")
    p.add_argument("output", help="出力PDF")
    p.add_argument("--include", default="", help="変換対象ページ（例: 1,3,5-8）※1始まり")
    p.add_argument("--include-file", default="", help="変換対象ページ指定ファイル")
    p.add_argument("--exclude", default="", help="変換除外ページ（例: 1,3,5-8,12）※1始まり")
    p.add_argument("--exclude-file", default="", help="変換除外ページ指定ファイル（1行に1指定、例: 5-8）")
    p.add_argument("--keep-metadata", action="store_true", help="メタデータを可能な範囲で引き継ぐ")
    p.add_argument("--verbose", action="store_true", help="詳細ログを表示")
    p.add_argument("--upright", action="store_true",
                   help="回転(/Rotate)付きページを上向き表示に補正して貼る（変換ページのみ）")
    return p.parse_args()


def parse_page_spec(spec: str) -> set:
    """'1,3,5-8,12' -> 0-basedページ番号set"""
    pages = set()
    if not spec:
        return pages
    for token in spec.replace(" ", "").split(","):
        if not token:
            continue
        if "-" in token:
            a, b = token.split("-", 1)
            if a.isdigit() and b.isdigit():
                start = int(a)
                end = int(b)
                if start > end:
                    start, end = end, start
                for p in range(start, end + 1):
                    pages.add(p - 1)
        else:
            if token.isdigit():
                pages.add(int(token) - 1)
    return pages


def load_include_pages(include: str, include_file: str) -> set:
    pages = set()
    pages |= parse_page_spec(include)

    if include_file:
        with open(include_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                pages |= parse_page_spec(line)
    return pages


def load_exclude_pages(exclude: str, exclude_file: str) -> set:
    pages = set()
    pages |= parse_page_spec(exclude)
    if exclude_file:
        with open(exclude_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                pages |= parse_page_spec(line)
    return pages


def get_a4_wh():
    """
    既にあなたの環境で有効だった方式：
    paper_sizes() は 0引数で辞書を返す。そこから 'a4' を取る。
    """
    return fitz.paper_sizes()["a4"]


def main():
    args = parse_args()

    src = fitz.open(args.input)
    dst = fitz.open()

    a4_w, a4_h = get_a4_wh()

    include_pages = load_include_pages(args.include, args.include_file)
    exclude_pages = load_exclude_pages(args.exclude, args.exclude_file)
    # 範囲外を除去（安全）
    include_pages = {p for p in include_pages if 0 <= p < len(src)}
    exclude_pages = {p for p in exclude_pages if 0 <= p < len(src)}

    for i in range(len(src)):
        # ✅ include優先ロジック
        if include_pages:
            is_convert = (i in include_pages)
        else:
            is_convert = (i not in exclude_pages)

        # --- 変換しないページ（コピー） ---
        if not is_convert:
            dst.insert_pdf(src, from_page=i, to_page=i)
            if args.verbose:
                sys.stderr.write(f"keep original (no conversion): page {i+1}\n")
            continue

        # --- 変換ページ ---
        sp = src.load_page(i)
        srect = sp.rect
        src_w, src_h = srect.width, srect.height

        out_w = src_w + a4_w
        out_h = max(src_h, a4_h)

        dp = dst.new_page(width=out_w, height=out_h)

        left_rect = fitz.Rect(0, 0, src_w, src_h)

        if args.upright:
            rot = sp.rotation
            dp.show_pdf_page(left_rect, src, i, rotate=-rot)
        else:
            dp.show_pdf_page(left_rect, src, i)

        if args.verbose:
            sys.stderr.write(
#                f"convert page {i+1}/{len(src)}\n"
                f"convert page {i+1}/{len(src)}  src=({src_w:.1f}x{src_h:.1f})  out=({out_w:.1f}x{out_h:.1f})\n"
            )

    if args.keep_metadata:
        try:
            dst.set_metadata(src.metadata or {})
        except Exception:
            pass

    dst.save(args.output)
    dst.close()
    src.close()

    if args.verbose:
        sys.stderr.write("completed.\n")


if __name__ == "__main__":
    main()