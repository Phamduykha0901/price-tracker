import io

import pandas as pd

from processing.cleaning import validate_dataframe


def _decode(data):
    # csv xuất từ Excel hay lệch bảng mã nên thử lần lượt
    for encoding in ("utf-8-sig", "cp1258", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Không đọc được bảng mã của file")


def _get_bytes(file):
    if hasattr(file, "getvalue"):  # file upload của streamlit
        return file.getvalue()
    if hasattr(file, "read"):
        return file.read()
    with open(file, "rb") as f:
        return f.read()


def read_table(file, filename):
    name = str(filename).lower()
    data = _get_bytes(file)
    try:
        if name.endswith(".csv"):
            # dòng bắt đầu bằng # là ghi chú nên bỏ
            lines = [line for line in _decode(data).splitlines() if not line.lstrip().startswith("#")]
            if not lines:
                raise ValueError("File rỗng")
            sep = ";" if lines[0].count(";") > lines[0].count(",") else ","
            return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, dtype=str)
        if name.endswith(".xlsx"):
            return pd.read_excel(io.BytesIO(data), dtype=object)  # giữ kiểu gốc của ô (số, ngày)
    except pd.errors.EmptyDataError:
        raise ValueError("File rỗng") from None
    except pd.errors.ParserError:
        raise ValueError("File CSV sai định dạng") from None
    except (OSError, KeyError, ImportError) as e:
        raise ValueError(f"Không đọc được file Excel: {e}") from None
    raise ValueError("Chỉ hỗ trợ file .csv và .xlsx")


def load_records(file, filename):
    df = read_table(file, filename)
    records, errors = validate_dataframe(df)
    return records, errors, len(df.dropna(how="all"))
