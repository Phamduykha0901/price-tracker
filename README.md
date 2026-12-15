# Hệ thống theo dõi và phân tích giá sản phẩm

Đồ án cuối kỳ môn Lập trình Python. Ứng dụng thu thập giá sản phẩm từ nhiều nguồn, lưu lịch sử giá,
so sánh giá giữa các cửa hàng, phân tích biến động giá và hiển thị bằng dashboard Streamlit.

Luồng xử lý: Nguồn dữ liệu → Thu thập → Làm sạch/xử lý → SQLite → Phân tích → Trực quan hóa (Plotly) → Streamlit

Ứng dụng online: https://price-tracker-ndurop7utqqeyd4qdgf7ph.streamlit.app/

## 1. Cài đặt

Yêu cầu Python 3.10 trở lên. Đã chạy thử với Streamlit 1.45 và bản mới nhất, pandas 2.x và 3.x.

Windows (PowerShell), chạy từng lệnh một:

```powershell
cd price_tracker
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS / Linux:

```bash
cd price_tracker
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 2. Chạy ứng dụng

```bash
streamlit run app.py
```

Mở trình duyệt tại http://localhost:8501. Lần chạy đầu tiên, chương trình tự tạo file `data/price_tracker.db`
từ `database/schema.sql`. **CSDL ban đầu rỗng**, cần nhập dữ liệu thật trước khi xem biểu đồ.

## 3. Chạy kiểm thử

```bash
pytest
```

Các test dùng CSDL tạm, không ảnh hưởng tới `data/price_tracker.db`. Test gồm: kiểm tra và làm sạch dữ liệu,
thống kê, CSDL (ràng buộc, CRUD, chống trùng), các collector (CSV/Excel, scraper, API, có giả lập mạng),
biểu đồ và chạy thử từng trang Streamlit bằng `streamlit.testing`.

## 4. Chức năng (7 trang)

| Trang | Nội dung |
|---|---|
| Dashboard | Số sản phẩm, số cửa hàng, giá trung bình/thấp nhất/cao nhất, sản phẩm giảm giá nhiều nhất, biểu đồ thống kê giá |
| Quản lý sản phẩm | Thêm, sửa, xóa, tìm kiếm, lọc theo thương hiệu và danh mục; quản lý cửa hàng |
| Thu thập dữ liệu | Nhập CSV/Excel, cập nhật giá thủ công, lấy giá từ web (URL + CSS selector), lấy dữ liệu từ API JSON |
| So sánh giá | So sánh 1 sản phẩm giữa các cửa hàng (giá tăng dần, chênh lệch, cửa hàng rẻ nhất), bảng tổng hợp mọi sản phẩm |
| Lịch sử giá | Biểu đồ đường, lọc theo cửa hàng và khoảng thời gian, % tăng giảm, sửa/xóa bản ghi |
| Phân tích dữ liệu | Trung bình, trung vị, min/max theo sản phẩm và cửa hàng, xu hướng, phát hiện giá cao/thấp bất thường: giữa các cửa hàng (so với trung vị giá của cùng sản phẩm) hoặc theo thời gian (IQR, Z-score) |
| Cảnh báo giá | Đặt, sửa, hủy, xóa giá mục tiêu; tự kiểm tra khi mở trang hoặc khi có giá mới |

## 5. Nguồn dữ liệu

Chương trình **không có dữ liệu mẫu và không tự sinh dữ liệu**. Nhóm tự thu thập giá từ các nguồn thực tế
rồi đưa vào bằng một trong bốn cách:

1. **Nhập file CSV/Excel (.xlsx)**: trang Thu thập dữ liệu, tab "Nhập từ file".
   - Cột bắt buộc: `product_name`, `store_name`, `price`.
   - Cột tùy chọn: `brand`, `category`, `collected_at` (dạng `2026-01-31 08:00:00` hoặc `31/01/2026`; để trống thì lấy thời điểm nhập).
   - Giá nhận các dạng như `1250000`, `1.250.000đ`, `1,250,000 VND`.
   - File CSV có thể dùng dấu `,` hoặc `;`, dòng bắt đầu bằng `#` được xem là ghi chú.
   - `data/sample_template.csv` **chỉ là file mẫu định dạng**, không phải dữ liệu thực tế. Các dòng mẫu bắt đầu bằng `[MAU]`
     sẽ bị từ chối khi nhập để tránh lẫn vào CSDL.
2. **Cập nhật giá thủ công**: chọn sản phẩm, cửa hàng, nhập giá và thời điểm.
3. **Lấy giá từ web (scraping)**: nhập URL sản phẩm và CSS selector của tên, giá. Chương trình:
   - chỉ chấp nhận URL http/https,
   - đọc `robots.txt` và không thu thập nếu trang không cho phép (hoặc không tải được robots.txt),
   - chờ tối thiểu 1 giây (mặc định 2 giây) giữa các request.
4. **Lấy dữ liệu từ API (JSON)**: nhập URL API, đường dẫn tới danh sách (ví dụ `data.items`), khóa tên và khóa giá
   (ví dụ `name`, `price`, có thể dùng dấu chấm cho khóa lồng nhau như `info.price`). Dùng cho API hoặc Open Data công khai.

Nhóm chỉ nên thu thập từ nguồn cho phép theo điều khoản sử dụng. Dữ liệu lấy từ web hoặc API đều ghi nguồn là `web`
trong bảng `price_history`. Mỗi bản ghi giá lưu cả `collected_at` (thời điểm ghi nhận giá) và `created_at`
(thời điểm lưu vào CSDL).

Tránh trùng lặp khi cập nhật: nếu giá mới bằng giá gần nhất của cùng sản phẩm và cửa hàng thì bỏ qua;
bảng `price_history` có ràng buộc UNIQUE (product_id, store_id, collected_at).

### Nguồn dữ liệu của nhóm
| Nguồn | Hình thức | Mô tả | Thời gian thu thập | Số bản ghi |
|---|---|---|---|---|
| Shopee (shopee.vn) | Ghi giá thủ công từ trang sản phẩm, có ảnh chụp màn hình từng lần ghi | Giá chuột không dây của 7 sản phẩm tại 17 shop (19 trang sản phẩm) | 3 lượt: lượt 1 ngày 08/12/2026 từ 18:24 đến 18:39, lượt 2 ngày 08/12/2026 từ 21:04 đến 21:15, lượt 3 ngày 11/12/2026 từ 16:54 đến 17:13 | 57 dòng ghi, trong đó 25 bản ghi được lưu vào CSDL (32 dòng giá không đổi bị bỏ qua) |

Dataset nằm ở `data/du_lieu_shopee.xlsx` (sheet `Du_lieu` là dữ liệu, sheet `Nguon_du_lieu` là danh sách shop kèm link).
Cột `ten_anh` ghi tên file ảnh chụp màn hình tương ứng, ảnh được lưu riêng bên ngoài mã nguồn. Để nạp vào ứng dụng:
trang Thu thập dữ liệu, tab Nhập từ file, chọn `data/du_lieu_shopee.xlsx`, bấm Lưu vào CSDL.

Các sản phẩm theo dõi (cùng một sản phẩm, cùng phân loại ở mọi shop):

| Sản phẩm | Phân loại | Số shop |
|---|---|---|
| INPHIC F1S | F1S (màu Đen) | 3 |
| Acer M155 | Đen | 3 |
| Rapoo MT560 | Vermeil | 2 |
| Logitech M240 | Đen | 3 |
| Logitech M331 | Đen | 3 |
| Logitech Lift Vertical | Trắng | 3 |
| Logitech M330 | Đen | 2 |

Cách ghi giá: giá hiển thị trên trang sản phẩm tại thời điểm xem, không áp mã giảm giá riêng của tài khoản.
Cột `note` ghi loại shop (Mall hoặc thường), tình trạng flash sale và việc trang đã hiển thị giá sau voucher hay chưa.

Hạn chế của dữ liệu:

- Chỉ có 3 lượt ghi (2 lượt cùng ngày 08/12, lượt 3 cách 3 ngày vào 11/12). 13 trên 19 trang sản phẩm giá không đổi qua cả ba lượt,
  6 trang có 2 mức giá. Chưa có cặp sản phẩm - shop nào đủ 4 lần ghi giá khác nhau nên xu hướng và phát hiện giá bất thường
  theo thời gian (cần từ 4 lần ghi giá khác nhau) vẫn chưa đủ dữ liệu. Các chức năng so sánh giá giữa các shop, dashboard,
  lịch sử giá, cảnh báo giá và phát hiện giá bất thường giữa các cửa hàng hoạt động đầy đủ.
  Ví dụ với ngưỡng 30%, hệ thống phát hiện TechZone Store HCM bán INPHIC F1S giá 255.000, cao hơn trung vị giá của sản phẩm
  này (159.000) khoảng 60%, và KIM LONG MALL SHOP bán Logitech M331 giá 459.000, cao hơn trung vị (349.670) khoảng 31%.
  Các giá này vẫn là giá hiển thị thật trên trang (TechZone flash sale ở lượt 1-2, Kim Long là Shopee Mall).
- 4 trang sản phẩm hiển thị giá sau voucher (Inphic VN, MLocal Vietnam Store ở lượt 1, MÁY TÍNH VIỆT PHONG, An Khang_Computer)
  và có trang đang flash sale hoặc Siêu Sale Sinh Nhật, nên giá giữa các shop không hoàn toàn cùng điều kiện.
- 5 lần giảm giá ở lượt 3 đều xảy ra khi trang có chương trình khuyến mãi 12.12 (flash sale, Siêu Sale Sinh Nhật hoặc voucher),
  nên là giá khuyến mãi tại thời điểm xem, chưa chắc là giá niêm yết giảm lâu dài.
- MLocal Vietnam Store (Acer M155) có giá 219.000 ở lượt 1 và 229.000 từ lượt 2 trở đi. Mức tăng 10.000đ này do cách trang hiển thị
  (lượt 1 hiện giá sau voucher, lượt 2 không hiện) nên không phải giá thực sự tăng.

## 6. Cơ sở dữ liệu

SQLite, 4 bảng (xem `database/schema.sql`):

- `products`: sản phẩm, UNIQUE (name, brand).
- `stores`: cửa hàng, name UNIQUE.
- `price_history`: lịch sử giá, khóa ngoại tới products và stores, CHECK (price > 0), UNIQUE (product_id, store_id, collected_at).
- `price_alerts`: cảnh báo giá, `store_id` rỗng nghĩa là theo dõi mọi cửa hàng, trạng thái active / triggered / cancelled.

Có index cho brand, category, (product_id, collected_at), store_id, status. Xóa sản phẩm hoặc cửa hàng sẽ xóa luôn
lịch sử giá và cảnh báo liên quan (ON DELETE CASCADE). Các hàm thêm/sửa/xóa/truy vấn nằm trong `database/crud.py`,
dùng câu lệnh có tham số.

## 7. Cách thêm nguồn dữ liệu mới

Mỗi nguồn dữ liệu chỉ cần tạo ra danh sách dict có các khóa `product_name`, `brand`, `category`, `store_name`,
`price`, `collected_at`, rồi gọi `crud.save_records(records, source="file")` (source là `file`, `web` hoặc `manual`).

1. Tạo file mới trong `collectors/`, ví dụ `my_collector.py`, viết hàm lấy dữ liệu và trả về danh sách dict ở trên
   (có thể tham khảo `collectors/api_collector.py`).
2. Làm sạch bằng `processing.cleaning.parse_price` và `parse_datetime` (hoặc đưa vào DataFrame rồi gọi `validate_dataframe`).
3. Thêm một tab mới trong `views/collect.py` để người dùng gọi hàm đó.
4. Viết test trong `tests/` (có thể giả lập `requests.get` như `tests/test_api_collector.py`).

## 8. Cấu trúc thư mục

```
price_tracker/
├── app.py                 # điểm chạy, sidebar điều hướng
├── requirements.txt
├── .streamlit/config.toml # theme (màu, nền)
├── assets/style.css       # css chung
├── database/              # connection.py, schema.sql, crud.py
├── collectors/            # file_importer.py, web_scraper.py, api_collector.py
├── processing/            # cleaning.py (kiểm tra, làm sạch), stats.py (thống kê, bất thường, xu hướng)
├── visualization/         # charts.py (biểu đồ Plotly dùng chung một template)
├── views/                 # mỗi trang một file có hàm render(), helpers.py chứa hàm dùng chung
├── data/                  # sample_template.csv (file mẫu), du_lieu_shopee.xlsx, nơi lưu price_tracker.db
└── tests/                 # pytest
```

## 9. Triển khai lên Internet

Ứng dụng đã được triển khai trên Streamlit Community Cloud:

- Ứng dụng online: https://price-tracker-ndurop7utqqeyd4qdgf7ph.streamlit.app/
- Mã nguồn (GitHub): https://github.com/Phamduykha0901/price-tracker

Lưu ý khi sử dụng bản online:

- Nếu ứng dụng đang "ngủ" do lâu không có người truy cập, bấm nút "Yes, get this app back up!" và đợi 1-2 phút.
- File SQLite không được giữ lâu dài trên dịch vụ này, nên dữ liệu nhập thêm sẽ mất khi ứng dụng khởi động lại.
  Dữ liệu Shopee của nhóm có sẵn trong `data/price_tracker.db` nên ứng dụng luôn có dữ liệu khi mở.

## 10. Một số lưu ý

- Giá dạng `12.500` được hiểu là 12.500 (dấu chấm ngăn cách hàng nghìn, theo cách viết của Việt Nam).
- Phát hiện giá bất thường có hai cách, kết quả đều chia thành giá cao và giá thấp. Cách "giữa các cửa hàng" so giá
  mới nhất của từng cửa hàng với trung vị giá của cùng sản phẩm, chỉ xét sản phẩm có từ 3 cửa hàng trở lên và lệch quá
  ngưỡng (mặc định 30%). Cách "theo thời gian" dùng IQR hoặc Z-score cho từng cặp sản phẩm - cửa hàng, cần ít nhất 4 lần
  ghi giá; Z-score với ít điểm khó vượt ngưỡng 3 (cần khoảng 11 điểm), có thể hạ ngưỡng hoặc dùng IQR.
- Các chỉ số tổng ở Dashboard (giá trung bình, thấp nhất, cao nhất) gộp mọi sản phẩm nên chỉ có ý nghĩa tham khảo
  khi các sản phẩm cùng nhóm hàng.
- Đặt biến môi trường `PRICE_TRACKER_DB` để dùng file CSDL khác.