# ReTech Audit · KHMT2 v4.3 · Menu gọn

Kiểm định điện thoại, ước tính giá bán lại và tạo hộ chiếu xanh. Trên Windows, mở **RUN.cmd** để chọn tác vụ. Hướng dẫn thao tác nằm tại đây để màn hình kiểm tra chỉ hiện các nút, chỉ số và trạng thái cần thiết.

## Bắt đầu

Bản 4.3 giữ 17 tác vụ của v4.2 và đổi cách chọn trong RUN.cmd. Phần kiểm định, Vision, giá, ML và lưu phiếu vẫn dùng mã v4.2. Cửa sổ máy chủ có thể hiện phiên bản 4.2. Menu quản trị dành cho người vận hành máy chủ, không phải cơ chế phân quyền. Người dùng mở website.

Nhập từng số rồi nhấn Enter. Chọn **0** để lùi một cấp hoặc thoát tại menu chính. Thử nhanh bằng **3 → 1**. Kiểm thử toàn bộ bằng **5 → 1 → 1**. Nếu chưa có Node.js, kết quả chỉ bao gồm Python.

## Tích hợp Vision 4.1

Bản này giữ luồng định giá và chẩn đoán của v4.0, tích hợp phần đọc thông tin máy, ngoại quan và pin từ vision_auditor.py trong secondary do Quang cung cấp. Chỉ tích hợp phần nguồn đang chạy. File vision_test.py trong secondary gồm các dòng chú thích, không có chức năng thực thi.

- **Kiểm tra thật** — Dùng mục 4 để nhập key nếu chưa có. Chọn mục 1 trên PC hoặc mục 2 rồi 1 trên điện thoại. Ảnh Giới thiệu phải thể hiện model và tổng dung lượng. Với iPhone 14 Pro 128GB, kiểm tra dòng đã khóa trước khi chọn tiếp 5 ảnh. Model được khóa theo phiên. Giá live vẫn cần ít nhất hai cửa hàng đủ điều kiện.
- **Thử từ chối** — Thử một ảnh không phải trang Giới thiệu. Nếu Vision trả cờ từ chối, server trả 422 cùng lý do, không tạo phiên. Thử đổi một ảnh vỏ thành ảnh đồ vật. Khi Vision từ chối bộ ảnh, server không gọi tiếp OCR pin, không tính giá, lưu phiếu hoặc cấp QR. Giao diện trở lại bước ảnh, giữ các phép đo trong cùng phiên còn hiệu lực. Kiểm tra độ nét tại ô tải ảnh là bước riêng trước Vision. Nhận diện sai vẫn có thể xảy ra.
- **Dữ liệu chung** — POST /api/v1/device-session giữ phone_model và thêm device_model, storage_gb. Backend chấp nhận is_valid_phone_image, error_reason của Quang và is_valid của bản cũ. Gemini phải trả cờ hợp lệ dạng boolean. Hai cờ mâu thuẫn hoặc sai kiểu sẽ dừng ở lỗi 502. Ảnh bị từ chối rõ ràng trả 422. Dữ liệu mẫu v4.0 không có cờ vẫn dùng được ở tầng replay. visual_brand tiếp tục là tùy chọn. Không đọc được pin trả null. Chi tiết identity và vision của phiếu thành công nằm trong khmt2_snapshots, tách khỏi dữ liệu tra cứu công khai. Không đổi DDL PostgreSQL.
- **Kiểm thử không gửi ảnh ra ngoài** — Mục 5 → 1 → 1 có test_vision41.py và test_vision_provider41.py mô phỏng Gemini, bao gồm ca iPhone 14 Pro đi qua giá thị trường và ML với dữ liệu giả lập. Mục 3 → 1 dùng ảnh mẫu và giá demo. Hai mục này không xác nhận hạn mức Gemini hay trạng thái cửa hàng.
- **Khi hợp nhất** — Chú ý backend/ai_engine/vision_auditor.py đã ghép hai phiên bản. Giữ logic từ chối trước khi yêu cầu các trường bị thiếu, visual_brand, cờ is_valid_phone_image và lý do error_reason. Không chép đè toàn bộ từ secondary vì luồng đo, lưu và báo giá ở hai bản khác nhau.

## Test nhanh bản 4.3

Sau khi cài thư viện, chọn **3 → 1** trên PC, mở http://127.0.0.1:8003/ và chọn Kiểm định. Dùng đúng 5 tệp JPG tương ứng trong `tests/sample_phones/phone_01`. Nhập tuổi máy nếu biết. Khi chuyển sang phần cứng, thử đặt hai ngón tay cùng lúc lên ô Đa điểm. Kiểm tra kết quả, tải ảnh thẻ và tra cứu lại mã RT. Trên điện thoại thật dùng mục **2** ở chế độ thật. Xem kho tin bằng nút Giá máy cũ rồi mở Kho giá tham khảo.

## Chạy lần đầu

1. Mở thư mục dự án có RUN.cmd. Nếu dùng gói cập nhật v4.3, giải nén đè ba tệp vào thư mục dự án v4.2 trước khi chạy. Cần Python 3.13 x64 và Python Launcher. Kiểm tra bằng `py -3.13 --version`.
2. Mở **RUN.cmd**. Chọn **3 → 1** để thử 5 ảnh, **1** để chạy thật hoặc **2** để dùng điện thoại. Lần đầu cần mạng để tạo môi trường và cài thư viện. Các lần sau sẽ dùng lại môi trường.
3. Trên PC, mở [ReTech](http://127.0.0.1:8003/). Giữ cửa sổ lệnh mở. Dùng Ctrl+C để dừng server. Nếu cổng 8003 đang bận, dừng server cũ trước.
4. Chế độ thật tự hỏi key khi chưa có. Để đổi key, dừng server rồi chọn **4**. Chỉ dán giá trị khóa Google AI Studio, kể cả khóa dài có dấu chấm. Ký tự sẽ ẩn. Chương trình xác nhận quyền đọc model trước khi lưu vào `.env`. Nếu xác nhận thất bại, file cũ được giữ nguyên. Biến GEMINI_API_KEY của Windows có thể ưu tiên hơn file. Việc đọc được model chưa bảo đảm còn hạn mức phân tích ảnh.

## Chuyển từ v4.0, v3.3 hoặc v3.2

Nếu đang dùng 4.0, sao lưu cả private/sales.csv và data/verified_extra.json nếu có. Chuyển hai file này riêng trên máy của bạn sau khi giải nén. Không đẩy lên Git.

Dừng máy chủ, lịch cập nhật và tiến trình cào giá trước khi sao lưu. Giữ nguyên thư mục cũ cho đến khi kiểm tra xong.

- Có thể chép riêng `.env` từ máy của bạn để dùng lại key. Kiểm tra hai biến DSN nếu đã kết nối cơ sở dữ liệu. Không sao chép `.venv`.
- Để giữ lịch sử giá, chép cả bộ `data/market_history.sqlite3`, `data/market.json` và `data/market_review.csv` từ bản cũ khi có. Giữ kèm các file SQLite phụ nếu có. Để giữ phiếu cũ, chép cả `backend/data/audits/`. Đừng ghi đè nếu bản mới đã phát sinh dữ liệu.
- Lịch Windows dùng chung tên ReTech-KHMT2-Market-24. Xem bằng **5 → 3 → 1**, gỡ lịch cũ bằng **5 → 3 → 3**, rồi bật lại bằng **5 → 3 → 2** ở thư mục mới.

## Menu RUN.cmd

| Chọn lần lượt | Tác vụ | Mục cũ v4.2 |
|---|---|---|
| 1 | PC, Gemini thật và giá thị trường | 1 |
| 2 | Điện thoại HTTPS, chọn 1 thật hoặc 2 mẫu | 3 |
| 3 → 1 | PC, 5 ảnh mẫu và giá mẫu | 17 |
| 3 → 2 | PC, 5 ảnh mẫu và giá qua mạng | 2 |
| 3 → 3 | Demo giao diện với dữ liệu giả lập | 14 |
| 4 | Cài hoặc đổi key Gemini | 9 |
| 5 → 1 → 1 | Kiểm thử KHMT2, gồm JavaScript khi có Node.js | 8 |
| 5 → 1 → 2 | Test giá và crawler | 11 |
| 5 → 1 → 3 | Test lưu phiếu | 12 |
| 5 → 2 | Cập nhật giá ngay | 4 |
| 5 → 3 → 1 | Xem lịch Windows | 10 |
| 5 → 3 → 2 | Bật lịch kiểm tra lúc 08 giờ và khi đăng nhập | 5 |
| 5 → 3 → 3 | Tắt lịch | 6 |
| 5 → 4 | Tìm và kiểm tra URL sản phẩm mới | 15 |
| 5 → 5 | Huấn luyện ML và mở báo cáo ml_output/report.html | 7 |
| 5 → 6 | Tạo mẫu CSV hoặc đánh giá ML giao dịch | 16 |
| 5 → 7 | Cài lại thư viện | 13 |

## Kiểm tra trên điện thoại

Máy tính và điện thoại cùng Wi-Fi riêng. Dùng `ipconfig` để lấy IPv4 Wi-Fi của máy tính. Chọn **2**, chọn chế độ, nhập IP và mở đúng địa chỉ HTTPS in trên màn hình. Ví dụ `https://192.168.1.142:8003/` chỉ áp dụng khi IP vẫn đúng. Chỉ cho phép kết nối trên mạng riêng tin cậy.

Máy tính cần mkcert và điện thoại cần tin cậy CA thử nghiệm của chính máy tính đó. Nếu đã thiết lập ở v3.2, dùng lại CA. Nếu chưa, cài bằng `winget install FiloSottile.mkcert`, mở lại PowerShell, chạy `mkcert -install` rồi `mkcert -CAROOT`. Chỉ chuyển **rootCA.pem** sang thiết bị thử nghiệm của bạn. Trên iOS, cài hồ sơ và bật tin cậy chứng nhận gốc trong Cài đặt chung → Giới thiệu. Gỡ CA khi kết thúc thử nghiệm. Không chia sẻ rootCA-key.pem. Trên iPhone có thể thêm trang vào Màn hình chính để giảm phần bị thanh Safari che.

1. Chọn Kiểm định. Ở chế độ thật, gửi ảnh Giới thiệu thấy tên máy và tổng dung lượng. Che IMEI, số sê-ri và thông tin cá nhân. Model được khóa theo phiên. OCR chưa chứng minh ảnh thuộc đúng máy đang mở web.
2. Chọn 5 ảnh mặt trước, mặt sau, hai cạnh và pin kèm Analytics. Ảnh thật sẽ được gửi đến Gemini. Chỉ dùng ảnh được phép xử lý.
3. Vuốt đủ 60 ô. Đổi hướng hoặc chuyển toàn màn hình có thể đặt lại lưới. Chạm để đổi 5 màu và tự xác nhận điểm chết. Giữ yên một giây rồi thả để thoát sớm.
4. Ngắt tai nghe, để âm lượng vừa phải, cấp quyền mic và giữ yên khi đo ba âm. Nghiêng máy theo hai trục khoảng 20°, cấp quyền vị trí và đợi hai mẫu.
5. Mở lần lượt camera sau và trước, hướng vào vật có chi tiết đủ sáng rồi đo ba khung hình mỗi mặt. Dữ liệu đo hỗ trợ sàng lọc. Thiếu quyền hay tín hiệu yếu chưa đủ để kết luận linh kiện hỏng.
6. Tạo kết quả, tải thẻ PNG hoặc tra cứu bằng mã RT. Người có mã hoặc QR có thể xem kết quả. QR liên kết có hiệu lực tối đa 30 phút khi server còn chạy và truy cập được. Có thể cần cấp lại sau khi khởi động lại.

## Giá và dữ liệu

Khi kiểm định thật hoặc replay có tra giá trong menu, backend tìm giá bán lẻ máy cũ theo đúng model và dung lượng. Mỗi lần gửi hợp lệ đều yêu cầu giá mới. Cửa hàng có thể dùng bộ nhớ đệm. Cần ít nhất hai tên miền độc lập sau lọc, độ chênh tối đa 30% trung vị. Nếu thiếu nguồn hoặc quá 45 giây ở bước tra giá, hệ thống có thể dừng định giá. Trang /market dùng để xem nguồn và lịch sử.

Khi đủ dữ liệu, giá tham chiếu thử nghiệm gồm 80% trung vị mới và 20% dự đoán ML. Nếu mô hình lỗi, thiếu nguồn đã học hoặc dự đoán lệch quá 20%, hệ thống dùng trung vị mới. Sau đó áp dụng khấu trừ một lần. Giá là ước tính. CO₂ thiếu dữ liệu hiển thị “Đang cập nhật”. Lịch cào tích lũy dữ liệu riêng. Không cần chạy mục 5 → 5 trước mỗi lần kiểm định.

## Dành cho nhóm phát triển

- Dùng `requirements-khmt2.txt` cho bản độc lập. File này đã gọi `requirements-ml.txt`. Giữ `requirements.txt` của nhóm. API có tại `/docs`, tình trạng server tại `/health`. Luồng chính dùng `/api/v1/device-session`, `/api/v1/audit/measured` và `/api/v1/audits/{audit_id}`.
- Mặc định lưu SQLite trong `backend/data/audits/audit_store.sqlite3`. Một transaction giữ phiếu, phiên, chi tiết AI, phần cứng, định giá và khấu trừ. Phiếu có thể chứa dữ liệu nhạy cảm. Dùng một worker cho phiên và QR tạm.
- PostgreSQL tùy chọn chỉ dùng database thử riêng. Đặt RETECH_AUDIT_DSN trong `.env` rồi chạy một lần `.\.venv\Scripts\python.exe -m backend.init_stage`. Schema khmt2_stage phục vụ thử nghiệm, cần đối chiếu DDL chính thức với nhóm. RETECH_PRICE_DSN độc lập, nên dùng quyền đọc public.phone_models và public.phone_prices. Menu thật dùng giá thị trường, còn bảng chuẩn cung cấp chi phí và CO₂. Để dùng giá catalog trực tiếp, đặt AUDIT_MODE=real và PRICE_SOURCE=catalog rồi chạy `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8003`.
- Có thể chạy toàn bộ test Python bằng `.\.venv\Scripts\python.exe -m pytest -q`. Test trình duyệt trong `tests/test_khmt2_backend/browser_*.py` cần Playwright, Chromium và server đúng chế độ. Để replay không gọi cửa hàng, bỏ biến LIVE_REPLAY và chạy `.\.venv\Scripts\python.exe -m tests.test_khmt2_backend.start_demo --mode replay --market --port 8003`.
- Docker demo dùng `docker build -t retech-khmt2 .` rồi `docker run --rm -p 127.0.0.1:8000:8000 retech-khmt2`. Dữ liệu trong container sẽ mất khi xóa nếu chưa gắn volume.
- Giữ các script Git của nhóm trong scripts. Đọc trước khi chạy vì 1.ps1 có thể gộp main và 3.ps1 có thể đẩy commit. RUN.cmd không thao tác Git. Trước khi đẩy lên `feat/khmt2-audit-engine`, kiểm tra `git status` và `git diff --cached`. Loại khóa, chứng chỉ, dữ liệu cá nhân, phiếu thử và môi trường ảo.

## Ghi chú phát triển 4.0

### Dữ liệu và nguồn giá

File `data/retail_20261224.csv` là ảnh chụp dữ liệu ngày 24/12/2026 do nhóm cung cấp, gồm 274 tin, 201 cặp tên máy và dung lượng, 8 hãng. Có 50 tin hết hàng và 4 tin mâu thuẫn giá. Có thể lọc theo cửa hàng, tên máy và tình trạng trên /market. Không dùng trực tiếp các tin này trong giá live hoặc làm nhãn giao dịch.

Ban đầu có 76 URL cho 25 phiên bản. Mục 5 → 4 quét trang danh mục trong danh sách miền cho phép, tuân theo robots.txt, chỉ theo liên kết cùng miền hợp lệ, bỏ trang có tham số và kiểm tra lại từng trang sản phẩm bằng bộ đọc hiện có. Chỉ giá niêm yết còn hàng khớp phiên bản và tình trạng mới được thêm. Kết quả nằm trong `data/discovery_report.json` và `data/verified_extra.json`. Nếu không có URL mới đạt yêu cầu, danh sách giữ nguyên. Chạy tiếp mục 5 → 2 để làm mới bảng giá. Tỷ lệ đọc được tính trên các dòng của bản lưu, không phải tỷ lệ hoạt động dài hạn. Số máy có thể định giá phụ thuộc vào dữ liệu truy cập được. Ứng dụng vẫn yêu cầu tối thiểu hai cửa hàng độc lập khi kiểm định thật.

### Đo và đánh giá

- Tùy thiết bị, trình duyệt ghi số điểm chạm đồng thời, độ dao động mức âm, mức hài bậc hai so với âm chính, khoảng cách thời gian lớn nhất giữa các sự kiện nghiêng, chế độ lấy nét và khoảng biến thiên độ chi tiết trong ba khung hình. Mức hài phản ánh cả loa, phòng và mic. Đây không phải phép đo THD đã hiệu chuẩn. Chế độ nét và độ chi tiết chưa chứng minh khả năng tự lấy nét. Điểm chết vẫn do người dùng quan sát.
- Chỉ báo chống khai sai đối chiếu nền tảng trình duyệt và thương hiệu đọc từ vỏ với model OCR. Máy tính có thể gửi nền tảng không xác định. Bốn tệp ảnh ngoại quan được băm trong chế độ thật. Bộ nhớ của một worker giữ tối đa 4.096 dấu vân tay tệp, tối đa 24 giờ từ khi ghi đầu tiên. Tắt server sẽ mất dấu. Ảnh bị chỉnh sửa có thể vượt kiểm tra. Cảnh báo yêu cầu đối chiếu, không khẳng định gian lận và không tự trừ giá.
- Điểm thử nghiệm do KHMT2 đề xuất, chưa được hiệu chuẩn bằng dữ liệu kỹ thuật viên. Sức khỏe bắt đầu từ 100, trừ 0/8/22 theo hạng A/B/C, 0,4 cho mỗi điểm phần trăm pin hụt, 20 nếu màn hình báo lỗi và 10 nếu cảnh báo linh kiện. Tái sử dụng gồm 70% điểm sức khỏe và 30% tỷ lệ giá đề xuất trên giá tham chiếu. Không chấm hai điểm này nếu thiếu pin hoặc phép đo chưa kết luận. Tin cậy lấy độ tin cậy ngoại quan nhân 100 rồi trừ 15 mỗi cảnh báo, tối thiểu 0. Chỉ dùng như chỉ báo rà soát.
- Khi thông tin chưa đủ, ưu tiên kiểm tra thêm. Các kịch bản gồm dùng tiếp, bán lại, sửa chữa, thu hồi linh kiện hoặc tái chế. Lựa chọn giả định sau kiểm tra kỹ thuật chỉ ở trình duyệt, không thay đổi phiếu. Không tự kết luận thải bỏ từ một điểm số.
- Khối lượng máy trích từ Apple [11 Pro](https://support.apple.com/en-us/111879), [13](https://support.apple.com/en-us/111872), [14 Pro](https://support.apple.com/en-us/111849). Kịch bản trì hoãn thải bỏ tính toàn bộ khối lượng thiết bị tiếp tục dùng. Khi khớp hệ số sản xuất theo đúng phiên bản trong `data/khmt2_evidence.json`, có thể nhập giả định phát thải sửa chữa để tính chênh lệch. Kết quả chỉ tính trong trình duyệt, chưa bao gồm vận chuyển hay giai đoạn sử dụng. Không dùng làm tín chỉ carbon.

### ML giao dịch thật

Mục 5 → 6 tạo file trống `private/sales.csv`. Chỉ nhập giao dịch đã chốt có quyền sử dụng, bỏ mọi thông tin nhận dạng cá nhân. Mỗi giao dịch một dòng, giữ nguyên tiêu đề. CSV theo UTF-8, dấu phẩy, giá nguyên đồng.

| Cột | Nội dung |
|---|---|
| sale_id, sold_on | Mã giao dịch ẩn danh duy nhất và ngày YYYY-MM-DD |
| phone_model, grade | Tên chính xác gồm dung lượng và hạng A, B hoặc C |
| battery_health, genuine, display_issue | Pin từ 0 đến 100, linh kiện chính hãng và lỗi màn hình dùng 1 có, 0 không |
| age_months | Tuổi máy 0 đến 240 tháng |
| market_vnd, sold_vnd | Giá tham chiếu tại thời điểm giao dịch và giá thực bán cùng kênh |

Chạy lại mục 5 → 6 sau khi cập nhật. Ngưỡng thử nghiệm theo từng phiên bản gồm ít nhất 60 giao dịch, 10 ngày có giao dịch và khoảng thời gian tối thiểu 30 ngày. Tách theo thời gian gần 80/20, cần tối thiểu 40 dòng huấn luyện và 10 dòng đánh giá. Random Forest học tỷ lệ giá bán trên giá tham chiếu. Chỉ hiện giá so sánh khi MAE thấp hơn cách dùng tỷ lệ trung bình, có tuổi máy, tín hiệu đủ và đầu vào nằm trong phạm vi dữ liệu. Mô hình được huấn luyện trong bộ nhớ và đọc lại khi CSV thay đổi. Thiếu nhãn thì giữ luồng giá hiện tại. Giá giao dịch thử nghiệm không trừ chi phí thêm và không thay thế giá chính trên phiếu.

### Bàn giao API

Nhóm cần thống nhất bổ sung trước khi gộp. Không đổi tên trường cũ. Payload đo có thể thêm max_contacts, age_months, platform_hint, audio.spread_db, audio.harmonic_db, motion.gap_ms và focus_mode trên khung hình. Module AI có thêm visual_brand và is_valid cho ngoại quan. Phản hồi kiểm định đo có thêm circular gồm điểm, hướng xử lý, cảnh báo, chỉ số đo, chi phí, môi trường và giá đối chiếu. Dữ liệu bổ sung lưu trong khmt2_snapshots qua transaction hiện có. API GET /api/v1/retail-observations phục vụ kho giá tham khảo. Chưa cập nhật DDL chính thức của nhóm. Trước khi merge cần kiểm tra phần thay đổi AI với Quang, frontend và hợp đồng lưu dữ liệu với Nhàng.

## Kiểm tra bản tích hợp 4.1

Bộ kiểm thử đã chạy trên Linux với Python 3.12 và Chromium. Có 161 bài Python, 22 bài kiểm tra con và 11 bài JavaScript đạt. Kiểm tra trình duyệt gồm thay ảnh sau khi Vision từ chối, giữ 7 bước đo, tạo thẻ, tải PNG, tra cứu, cấp lại QR và tìm giá. Dữ liệu thiết bị, kết quả AI và nguồn bán lẻ trong kiểm thử được mô phỏng hoặc dùng bộ mẫu. Hai ca iPhone 14 Pro 128 GB và 256 GB kiểm tra khóa dung lượng với nguồn giả lập, không xác nhận cả hai dung lượng có giá trực tiếp. Máy dùng proxy SOCKS cần socksio, đã thêm vào requirements-khmt2.txt. Chưa xác minh bằng key thật, iPhone thật, Windows hoặc cơ sở dữ liệu PostgreSQL của nhóm.
