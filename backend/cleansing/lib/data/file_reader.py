"""
ファイル読み込みユーティリティ

対応フォーマット:
- CSV (.csv)
- Excel (.xlsx, .xls)
- TSV (.tsv, .txt)
- JSON (.json)
"""

import pandas as pd
import streamlit as st
from typing import Optional, Dict, Any, List, BinaryIO
from pathlib import Path


# ============================================
# デフォルト設定
# ============================================
DEFAULT_FILE_SETTINGS = {
    "encoding": "utf-8",
    "csv_delimiter": ",",
    "tsv_delimiter": "\t",
    "excel_sheet": 0,  # 最初のシート
    "header_row": 0,   # 最初の行をヘッダーとして使用
    "skip_rows": 0,
    "na_values": ["", "NA", "N/A", "null", "NULL", "None", "-"],
}

# エンコーディング選択肢
ENCODING_OPTIONS = [
    "utf-8",
    "utf-8-sig",  # BOM付きUTF-8
    "shift_jis",
    "cp932",      # Windows日本語
    "euc-jp",
    "iso-2022-jp",
    "latin-1",
]

# 区切り文字選択肢
DELIMITER_OPTIONS = {
    "カンマ (,)": ",",
    "タブ (\\t)": "\t",
    "セミコロン (;)": ";",
    "パイプ (|)": "|",
    "スペース": " ",
}


def init_file_settings():
    """ファイル読み込み設定の初期化"""
    if "file_settings" not in st.session_state:
        st.session_state.file_settings = DEFAULT_FILE_SETTINGS.copy()


def render_file_settings_panel():
    """ファイル読み込み設定パネル（サイドバー用）"""
    init_file_settings()
    settings = st.session_state.file_settings

    with st.expander("📁 ファイル読込設定", expanded=False):
        # エンコーディング
        current_encoding = settings["encoding"]
        encoding_idx = ENCODING_OPTIONS.index(current_encoding) if current_encoding in ENCODING_OPTIONS else 0
        settings["encoding"] = st.selectbox(
            "エンコーディング",
            ENCODING_OPTIONS,
            index=encoding_idx,
            key="file_encoding",
            help="日本語ファイルで文字化けする場合は shift_jis や cp932 を試してください"
        )

        # 区切り文字（CSV/テキスト用）
        st.markdown("**CSV/テキスト設定**")
        delimiter_labels = list(DELIMITER_OPTIONS.keys())
        current_delim = settings["csv_delimiter"]
        delim_idx = list(DELIMITER_OPTIONS.values()).index(current_delim) if current_delim in DELIMITER_OPTIONS.values() else 0
        selected_delim_label = st.selectbox(
            "区切り文字",
            delimiter_labels,
            index=delim_idx,
            key="file_delimiter"
        )
        settings["csv_delimiter"] = DELIMITER_OPTIONS[selected_delim_label]

        # ヘッダー行
        settings["header_row"] = st.number_input(
            "ヘッダー行（0始まり）",
            min_value=0,
            max_value=100,
            value=settings["header_row"],
            key="file_header_row",
            help="0 = 最初の行をヘッダーとして使用"
        )

        # スキップ行
        settings["skip_rows"] = st.number_input(
            "スキップ行数",
            min_value=0,
            max_value=100,
            value=settings["skip_rows"],
            key="file_skip_rows",
            help="ヘッダー前にスキップする行数"
        )

        # Excel シート
        st.markdown("**Excel設定**")
        settings["excel_sheet"] = st.number_input(
            "シート番号（0始まり）",
            min_value=0,
            max_value=50,
            value=settings["excel_sheet"],
            key="file_excel_sheet",
            help="0 = 最初のシート"
        )

        # リセットボタン
        if st.button("デフォルトに戻す", key="reset_file_settings"):
            st.session_state.file_settings = DEFAULT_FILE_SETTINGS.copy()
            st.rerun()

        # 現在の設定表示
        st.caption(f"エンコード: {settings['encoding']} | 区切り: {repr(settings['csv_delimiter'])}")


def get_file_extension(filename: str) -> str:
    """ファイル拡張子を取得"""
    return Path(filename).suffix.lower()


def detect_file_type(filename: str) -> str:
    """ファイルタイプを検出"""
    ext = get_file_extension(filename)
    if ext in [".csv"]:
        return "csv"
    elif ext in [".xlsx", ".xls"]:
        return "excel"
    elif ext in [".tsv", ".txt"]:
        return "tsv"
    elif ext in [".json"]:
        return "json"
    else:
        return "unknown"


def read_file(
    file: BinaryIO,
    filename: str,
    settings: Optional[Dict[str, Any]] = None
) -> pd.DataFrame:
    """
    ファイルを読み込んでDataFrameを返す

    Args:
        file: ファイルオブジェクト
        filename: ファイル名（拡張子判定用）
        settings: 読み込み設定（Noneの場合はセッション設定を使用）

    Returns:
        pd.DataFrame
    """
    if settings is None:
        init_file_settings()
        settings = st.session_state.file_settings

    file_type = detect_file_type(filename)

    try:
        if file_type == "csv":
            return read_csv(file, settings)
        elif file_type == "excel":
            return read_excel(file, settings)
        elif file_type == "tsv":
            return read_tsv(file, settings)
        elif file_type == "json":
            return read_json(file, settings)
        else:
            # 不明な場合はCSVとして試行
            return read_csv(file, settings)

    except UnicodeDecodeError:
        # エンコーディングエラーの場合、別のエンコーディングを試行
        file.seek(0)
        for enc in ["utf-8", "shift_jis", "cp932", "latin-1"]:
            try:
                if file_type == "csv":
                    return pd.read_csv(file, encoding=enc)
                elif file_type == "tsv":
                    return pd.read_csv(file, encoding=enc, sep="\t")
            except:
                file.seek(0)
                continue
        raise ValueError(f"ファイルの読み込みに失敗しました。エンコーディングを確認してください。")


def read_csv(file: BinaryIO, settings: Dict[str, Any]) -> pd.DataFrame:
    """CSVファイルを読み込む"""
    return pd.read_csv(
        file,
        encoding=settings.get("encoding", "utf-8"),
        delimiter=settings.get("csv_delimiter", ","),
        header=settings.get("header_row", 0),
        skiprows=settings.get("skip_rows", 0) or None,
        na_values=settings.get("na_values", DEFAULT_FILE_SETTINGS["na_values"]),
    )


def read_tsv(file: BinaryIO, settings: Dict[str, Any]) -> pd.DataFrame:
    """TSV/テキストファイルを読み込む"""
    return pd.read_csv(
        file,
        encoding=settings.get("encoding", "utf-8"),
        delimiter=settings.get("tsv_delimiter", "\t"),
        header=settings.get("header_row", 0),
        skiprows=settings.get("skip_rows", 0) or None,
        na_values=settings.get("na_values", DEFAULT_FILE_SETTINGS["na_values"]),
    )


def read_excel(file: BinaryIO, settings: Dict[str, Any]) -> pd.DataFrame:
    """Excelファイルを読み込む"""
    sheet = settings.get("excel_sheet", 0)
    header = settings.get("header_row", 0)
    skiprows = settings.get("skip_rows", 0)

    return pd.read_excel(
        file,
        sheet_name=sheet,
        header=header,
        skiprows=skiprows or None,
        na_values=settings.get("na_values", DEFAULT_FILE_SETTINGS["na_values"]),
    )


def read_json(file: BinaryIO, settings: Dict[str, Any]) -> pd.DataFrame:
    """JSONファイルを読み込む"""
    return pd.read_json(
        file,
        encoding=settings.get("encoding", "utf-8"),
    )


def get_excel_sheet_names(file: BinaryIO) -> List[str]:
    """Excelファイルのシート名一覧を取得"""
    try:
        xl = pd.ExcelFile(file)
        return xl.sheet_names
    except:
        return []


# サポートするファイル拡張子
SUPPORTED_EXTENSIONS = ["csv", "xlsx", "xls", "tsv", "txt", "json"]
