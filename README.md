# ReTech Audit · KHMT2 v3.3 Clean

Kiểm định điện thoại, ước tính giá bán lại và tạo hộ chiếu xanh. Trên Windows, mở **RUN.cmd** để chọn tác vụ. Hướng dẫn thao tác nằm tại đây để màn hình kiểm tra chỉ hiện các nút, chỉ số và trạng thái cần thiết.

## Chạy lần đầu

1. Giải nén vào thư mục riêng, ví dụ `D:\Ino\ReTech_KHMT2_v3.3`. Cần Python 3.13 x64 và Python Launcher. Kiểm tra bằng `py -3.13 --version`.
2. Mở **RUN.cmd**. Chọn **2** để thử 5 ảnh, **1** để chạy thật hoặc **3** để dùng điện thoại. Lần đầu cần mạng để tạo môi trường và cài thư viện. Các lần sau sẽ dùng lại môi trường.
3. Trên PC, mở [ReTech](http://127.0.0.1:8003/). Giữ cửa sổ lệnh mở. Dùng Ctrl+C để dừng server. Nếu cổng 8003 đang bận, dừng server cũ trước.
4. Chế độ thật tự hỏi key khi chưa có. Để đổi key, dừng server rồi chọn **9**. Chỉ dán giá trị khóa Google AI Studio, kể cả khóa dài có dấu chấm. Ký tự sẽ ẩn. Chương trình xác nhận quyền đọc model trước khi lưu vào `.env`. Nếu xác nhận thất bại, file cũ được giữ nguyên. Biến GEMINI_API_KEY của Windows có thể ưu tiên hơn file. Việc đọc được model chưa bảo đảm còn hạn mức phân tích ảnh.

## Chuyển từ v3.2

Dừng máy chủ, lịch cập nhật và tiến trình cào giá trước khi sao lưu. Giữ nguyên thư mục cũ cho đến khi kiểm tra xong.

- Có thể chép riêng `.env` từ máy của bạn để dùng lại key. Kiểm tra hai biến DSN nếu đã kết nối cơ sở dữ liệu. Không sao chép `.venv`.
- Để giữ lịch sử giá, chép cả bộ `data/market_history.sqlite3`, `data/market.json` và `data/market_review.csv` từ bản cũ khi có. Giữ kèm các file SQLite phụ nếu có. Để giữ phiếu cũ, chép cả `backend/data/audits/`. Đừng ghi đè nếu bản mới đã phát sinh dữ liệu.
- Lịch Windows dùng chung tên ReTech-KHMT2-Market-24. Xem bằng **10**, gỡ lịch trỏ đến thư mục cũ bằng **6**, rồi bật lại bằng **5** ở thư mục mới.

## Menu RUN.cmd

| Số | Tác vụ |
|---|---|
| 1 | PC, Gemini thật và giá thị trường |
| 2 | PC, nhận diện mẫu iPhone 13 128GB với 5 ảnh trong `tests/sample_phones/phone_01/`. Vẫn cần mạng để lấy giá |
| 3 | HTTPS trên điện thoại, chọn thật hoặc mẫu |
| 4 | Cập nhật giá máy cũ ngay, gồm dữ liệu theo tình trạng |
| 5 / 6 / 10 | Bật, gỡ hoặc xem lịch Windows. Lịch kiểm tra lúc 08 giờ và khi đăng nhập, chỉ cập nhật khi đến hạn |
| 7 | Huấn luyện ML và mở báo cáo `ml_output/report.html` |
| 8 | Test Python KHMT2 và test JavaScript nếu có Node.js |
| 9 | Nhập hoặc thay key Gemini |
| 11 / 12 | Test thu thập giá hoặc test lưu phiếu |
| 13 | Chạy lại bước cài thư viện khi môi trường gặp lỗi |
| 14 | Chạy mock trên PC với dữ liệu giả lập để kiểm tra giao diện |
| 0 | Thoát |

## Kiểm tra trên điện thoại

Máy tính và điện thoại cùng Wi-Fi riêng. Dùng `ipconfig` để lấy IPv4 Wi-Fi của máy tính. Chọn **3**, chọn chế độ, nhập IP và mở đúng địa chỉ HTTPS in trên màn hình. Ví dụ `https://192.168.1.142:8003/` chỉ áp dụng khi IP vẫn đúng. Chỉ cho phép kết nối trên mạng riêng tin cậy.

Máy tính cần mkcert và điện thoại cần tin cậy CA thử nghiệm của chính máy tính đó. Nếu đã thiết lập ở v3.2, dùng lại CA. Nếu chưa, cài bằng `winget install FiloSottile.mkcert`, mở lại PowerShell, chạy `mkcert -install` rồi `mkcert -CAROOT`. Chỉ chuyển **rootCA.pem** sang thiết bị thử nghiệm của bạn. Trên iOS, cài hồ sơ và bật tin cậy chứng nhận gốc trong Cài đặt chung → Giới thiệu. Gỡ CA khi kết thúc thử nghiệm. Không chia sẻ rootCA-key.pem. Trên iPhone có thể thêm trang vào Màn hình chính để giảm phần bị thanh Safari che.

1. Chọn Kiểm định. Ở chế độ thật, gửi ảnh Giới thiệu thấy tên máy và tổng dung lượng. Che IMEI, số sê-ri và thông tin cá nhân. Model được khóa theo phiên. OCR chưa chứng minh ảnh thuộc đúng máy đang mở web.
2. Chọn 5 ảnh mặt trước, mặt sau, hai cạnh và pin kèm Analytics. Ảnh thật sẽ được gửi đến Gemini. Chỉ dùng ảnh được phép xử lý.
3. Vuốt đủ 60 ô. Đổi hướng hoặc chuyển toàn màn hình có thể đặt lại lưới. Chạm để đổi 5 màu và tự xác nhận điểm chết. Giữ yên một giây rồi thả để thoát sớm.
4. Ngắt tai nghe, để âm lượng vừa phải, cấp quyền mic và giữ yên khi đo ba âm. Nghiêng máy theo hai trục khoảng 20°, cấp quyền vị trí và đợi hai mẫu.
5. Mở lần lượt camera sau và trước, hướng vào vật có chi tiết đủ sáng rồi đo ba khung hình mỗi mặt. Dữ liệu đo hỗ trợ sàng lọc. Thiếu quyền hay tín hiệu yếu chưa đủ để kết luận linh kiện hỏng.
6. Tạo kết quả, tải thẻ PNG hoặc tra cứu bằng mã RT. Người có mã hoặc QR có thể xem kết quả. QR liên kết có hiệu lực tối đa 30 phút khi server còn chạy và truy cập được. Có thể cần cấp lại sau khi khởi động lại.

## Giá và dữ liệu

Khi kiểm định thật hoặc replay trong menu, backend tìm giá bán lẻ máy cũ theo đúng model và dung lượng. Mỗi lần gửi hợp lệ đều yêu cầu giá mới. Cửa hàng có thể dùng bộ nhớ đệm. Cần ít nhất hai tên miền độc lập sau lọc, độ chênh tối đa 30% trung vị. Nếu thiếu nguồn hoặc quá 45 giây ở bước tra giá, hệ thống có thể dừng định giá. Trang /market dùng để xem nguồn và lịch sử.

Khi đủ dữ liệu, giá tham chiếu thử nghiệm gồm 80% trung vị mới và 20% dự đoán ML. Nếu mô hình lỗi, thiếu nguồn đã học hoặc dự đoán lệch quá 20%, hệ thống dùng trung vị mới. Sau đó áp dụng khấu trừ một lần. Giá là ước tính. CO₂ thiếu dữ liệu hiển thị “Đang cập nhật”. Lịch cào tích lũy dữ liệu riêng. Không cần chạy mục 7 trước mỗi lần kiểm định.

## Dành cho nhóm phát triển

- Dùng `requirements-khmt2.txt` cho bản độc lập. File này đã gọi `requirements-ml.txt`. Giữ `requirements.txt` của nhóm. API có tại `/docs`, tình trạng server tại `/health`. Luồng chính dùng `/api/v1/device-session`, `/api/v1/audit/measured` và `/api/v1/audits/{audit_id}`.
- Mặc định lưu SQLite trong `backend/data/audits/audit_store.sqlite3`. Một transaction giữ phiếu, phiên, chi tiết AI, phần cứng, định giá và khấu trừ. Phiếu có thể chứa dữ liệu nhạy cảm. Dùng một worker cho phiên và QR tạm.
- PostgreSQL tùy chọn chỉ dùng database thử riêng. Đặt RETECH_AUDIT_DSN trong `.env` rồi chạy một lần `.\.venv\Scripts\python.exe -m backend.init_stage`. Schema khmt2_stage phục vụ thử nghiệm, cần đối chiếu DDL chính thức với nhóm. RETECH_PRICE_DSN độc lập, nên dùng quyền đọc public.phone_models và public.phone_prices. Menu thật dùng giá thị trường, còn bảng chuẩn cung cấp chi phí và CO₂. Để dùng giá catalog trực tiếp, đặt AUDIT_MODE=real và PRICE_SOURCE=catalog rồi chạy `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8003`.
- Có thể chạy toàn bộ test Python bằng `.\.venv\Scripts\python.exe -m pytest -q`. Test trình duyệt trong `tests/test_khmt2_backend/browser_*.py` cần Playwright, Chromium và server đúng chế độ. Để replay không gọi cửa hàng, bỏ biến LIVE_REPLAY và chạy `.\.venv\Scripts\python.exe -m tests.test_khmt2_backend.start_demo --mode replay --market --port 8003`.
- Docker demo dùng `docker build -t retech-khmt2 .` rồi `docker run --rm -p 127.0.0.1:8000:8000 retech-khmt2`. Dữ liệu trong container sẽ mất khi xóa nếu chưa gắn volume.
- Giữ các script Git của nhóm trong scripts. Đọc trước khi chạy vì 1.ps1 có thể gộp main và 3.ps1 có thể đẩy commit. RUN.cmd không thao tác Git. Trước khi đẩy lên `feat/khmt2-audit-engine`, kiểm tra `git status` và `git diff --cached`. Loại khóa, chứng chỉ, dữ liệu cá nhân, phiếu thử và môi trường ảo.
