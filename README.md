ReTech Audit | KHMT2 v4.3
ReTech Audit giúp người dùng kiểm tra tình trạng điện thoại trước khi quyết định dùng tiếp, sửa chữa hay bán lại. Sau khi nhận diện máy và kiểm tra phần cứng, hệ thống ước tính giá bán lại, liệt kê từng khoản khấu trừ và tạo hộ chiếu xanh kèm mã QR.

Nếu chỉ muốn chạy thử, mở RUN.cmd, chọn 3 → 1 rồi vào ReTech Audit. Chế độ này dùng 5 ảnh có sẵn và giá mẫu, không cần key Gemini.

Ở v4.3, nhóm gom 17 lựa chọn của v4.2 vào 5 mục chính. Phần nhận diện, kiểm tra máy, định giá và lưu phiếu vẫn giữ nguyên nên cửa sổ chạy server có thể hiện v4.2. Người dùng thao tác trên web. Menu bảo trì nằm trong RUN.cmd và chưa có phân quyền riêng.
Chạy trên Windows
Máy cần Python 3.13 x64 và Python Launcher. Mở PowerShell và chạy py -3.13 --version để kiểm tra. Nếu đang nâng cấp bằng gói cập nhật v4.3, chép đè 3 file trong gói vào thư mục v4.2. Nếu đã lấy bản v4.3 từ Git thì bỏ qua bước này.
1. Mở RUN.cmd ở thư mục gốc. Lần đầu chạy cần có mạng để cài thư viện. Những lần sau chương trình dùng lại môi trường đã tạo.
2. Nhập từng số rồi nhấn Enter. Chọn 0 để quay lại hoặc thoát nếu đang ở menu chính.
3. Giữ cửa sổ lệnh mở trong lúc dùng web. Nhấn Ctrl+C để dừng server. Nếu cổng 8003 đang bận, kiểm tra xem lần chạy trước đã tắt chưa.
Bạn muốn làm gì?	Chọn trong RUN.cmd
Kiểm định trên máy tính bằng Gemini và giá thị trường	1
Kiểm định trên điện thoại qua HTTPS	2 → 1 để chạy thật, 2 → 2 để dùng mẫu
Thử 5 ảnh trên máy tính	3 → 1 dùng giá mẫu, 3 → 2 tra giá qua mạng
Xem giao diện với dữ liệu giả lập	3 → 3
Nhập hoặc đổi key Gemini	4
Chạy test, cập nhật giá hoặc huấn luyện mô hình	5
Thử với 5 ảnh có sẵn
Trên trang chủ, chọn Kiểm định rồi tải 5 ảnh JPG trong tests/sample_phones/phone_01/ vào đúng ô. Có thể bỏ trống tuổi máy nếu chưa biết. Đến bước Đa điểm, đặt hai ngón tay lên màn hình cùng lúc. Khi có kết quả, thử tải thẻ PNG và tra cứu lại bằng mã RT.

Muốn xem các tin bán máy cũ mà nhóm đã thu thập, vào Giá máy cũ → Kho giá tham khảo. Bước này không bắt buộc khi kiểm định.
Cài key Gemini
Lần đầu chạy chế độ thật, chương trình sẽ hỏi key nếu máy chưa có. Để đổi key, dừng server rồi chọn 4. Dán nguyên giá trị key từ Google AI Studio, kể cả dấu chấm nếu có. Khi dán, cửa sổ lệnh sẽ không hiện ký tự.

Chương trình kiểm tra quyền truy cập model trước khi lưu key vào .env. Nếu kiểm tra thất bại, file cũ vẫn được giữ nguyên. Nếu đã đổi key mà ứng dụng vẫn dùng key cũ, kiểm tra biến môi trường GEMINI_API_KEY trên Windows. Key có quyền đọc thông tin model vẫn có thể hết hạn mức phân tích ảnh.
Kiểm định trên điện thoại
Kết nối với máy tính
Cho hai thiết bị kết nối cùng một mạng Wi-Fi riêng mà bạn tin cậy. Chạy ipconfig trên máy tính và tìm dòng IPv4 Address ở phần Wi-Fi.

Để dùng camera và mic qua HTTPS, máy tính cần có mkcert và điện thoại cần tin cậy chứng chỉ gốc của máy tính đó. Nếu đã thiết lập trên cùng máy từ bản trước, bạn có thể dùng lại.

Để cài lần đầu, chạy lệnh sau trong PowerShell.
winget install FiloSottile.mkcert
Sau đó mở lại PowerShell và chạy hai lệnh sau.
mkcert -install
mkcert -CAROOT
Trong thư mục vừa hiện ra, chỉ chuyển rootCA.pem sang điện thoại thử nghiệm của bạn. Không chia sẻ rootCA-key.pem. Trên iPhone, cài hồ sơ rồi vào Cài đặt chung → Giới thiệu → Cài đặt tin cậy chứng nhận để bật tin cậy cho chứng chỉ vừa cài. Gỡ chứng chỉ khi thử nghiệm xong.

Mở RUN.cmd, chọn 2, chọn chế độ rồi nhập IPv4 của máy tính. Trên điện thoại, mở đúng đường dẫn HTTPS mà chương trình hiển thị. Nếu thanh địa chỉ Safari che vùng kiểm tra cảm ứng, thêm trang vào Màn hình chính rồi mở lại từ biểu tượng vừa tạo.
Các bước kiểm tra
1. Nhận diện máy. Ở chế độ thật, tải ảnh trang Giới thiệu có tên máy và tổng dung lượng. Che IMEI, số sê-ri và thông tin cá nhân trước khi gửi. Kiểm tra lại kết quả, chẳng hạn iPhone 14 Pro 128GB. Hệ thống sẽ khóa model và dung lượng trong suốt phiên. Việc đọc ảnh chưa xác minh được ảnh có thuộc chính thiết bị đang mở web hay không.
2. Ngoại quan và pin. Chọn ảnh mặt trước, mặt sau, hai cạnh và ảnh pin kèm Analytics. Ở chế độ thật, hệ thống gửi ảnh đến Gemini. Chỉ dùng ảnh bạn có quyền chia sẻ.
3. Cảm ứng và màn hình. Vuốt qua đủ 60 ô. Nên chọn hướng màn hình và chế độ toàn màn hình trước khi vuốt vì thay đổi giữa chừng có thể làm lưới trở về ban đầu. Chạm để chuyển qua 5 màu và quan sát điểm chết. Muốn thoát sớm, giữ yên một giây rồi thả.
4. Loa, mic và cảm biến. Ngắt tai nghe, chỉnh âm lượng vừa phải, cấp quyền mic và giữ máy yên trong lúc đo ba âm. Sau đó nghiêng máy theo hai trục khoảng 20°, cấp quyền vị trí và đợi đủ hai mẫu.
5. Camera. Lần lượt mở camera sau và trước. Hướng máy vào vật có nhiều chi tiết, đủ sáng và đo ba khung hình với mỗi camera. Nếu thiếu quyền truy cập hoặc tín hiệu yếu, hãy kiểm tra lại trước khi kết luận phần cứng bị lỗi.
6. Xem kết quả. Tải thẻ PNG hoặc dùng mã RT để tra cứu. Ai có mã hoặc QR đều có thể xem kết quả. Liên kết QR có hiệu lực tối đa 30 phút khi server còn hoạt động và truy cập được. Nếu khởi động lại server, bạn có thể phải cấp lại QR.
Giá trên phiếu được tính thế nào?
Khi kiểm định thật hoặc chạy mẫu có tra giá qua mạng, mỗi lần gửi hợp lệ, backend sẽ tìm giá bán lẻ máy cũ đúng model và dung lượng. Ví dụ, giá của iPhone 14 Pro 128 GB và 256 GB được tra riêng. Trang bán hàng có thể trả dữ liệu lưu tạm nên giá lấy được có thể chậm hơn giá tại cửa hàng.

Sau khi lọc, hệ thống cần ít nhất hai nguồn từ các tên miền độc lập. Độ chênh giá tối đa là 30% giá trung vị. Nếu thiếu nguồn hoặc bước tra giá kéo dài quá 45 giây, hệ thống có thể dừng định giá.

Khi đủ dữ liệu, nhóm đang thử công thức sau.

Giá tham chiếu = 80% × giá trung vị vừa thu thập + 20% × giá dự đoán từ mô hình.

Nếu mô hình gặp lỗi, thiếu nguồn đã dùng khi huấn luyện hoặc dự đoán lệch quá 20% so với trung vị, hệ thống dùng giá trung vị. Sau đó, hệ thống trừ các khoản theo tình trạng máy một lần để đưa ra giá đề xuất. Giá này chỉ để tham khảo. Nếu thiếu dữ liệu CO₂, giao diện hiển thị Đang cập nhật.

Lịch thu thập giá giúp nhóm tích lũy dữ liệu theo thời gian. Bạn không cần huấn luyện lại mô hình trước mỗi lần kiểm định.
Dữ liệu tham khảo và nguồn giá
File data/retail_20261224.csv lưu 274 tin bán máy cũ ngày 24/12/2026, gồm 201 tổ hợp model và dung lượng của 8 hãng. Trong đó có 50 tin hết hàng và 4 tin có thông tin giá mâu thuẫn. Trang /market cho phép lọc theo cửa hàng, tên máy và tình trạng, đồng thời xem nguồn và lịch sử giá. Các tin trong file này không được dùng trực tiếp để báo giá hoặc làm dữ liệu giao dịch đã chốt.

Danh sách ban đầu có 76 đường dẫn cho 25 phiên bản máy. Để tìm thêm nguồn, chọn 5 → 4. Trình thu thập chỉ duyệt các tên miền được phép, tuân theo robots.txt, bỏ qua đường dẫn có tham số và kiểm tra lại từng trang sản phẩm cùng miền. Chỉ những tin còn hàng, có giá niêm yết và khớp phiên bản lẫn tình trạng máy mới được thêm vào danh sách.

Xem kết quả ở data/discovery_report.json và data/verified_extra.json. Nếu không tìm được nguồn phù hợp, danh sách giữ nguyên. Chọn 5 → 2 để cập nhật bảng giá. Tỷ lệ đọc được trong báo cáo chỉ phản ánh lần thu thập đó. Số máy có thể định giá sẽ thay đổi tùy nguồn truy cập được.
Quản trị và bảo trì
Chọn 5 ở menu chính. Bảng dưới đây ghi cả đường dẫn từ menu chính để tiện tra khi chạy lại.
Chức năng	Chọn lần lượt
Chạy toàn bộ test KHMT2	5 → 1 → 1
Kiểm tra giá và trình thu thập dữ liệu	5 → 1 → 2
Kiểm tra lưu phiếu	5 → 1 → 3
Cập nhật giá ngay	5 → 2
Xem, bật hoặc tắt lịch cập nhật trên Windows	5 → 3 → 1, 2 hoặc 3 tương ứng
Tìm và kiểm tra nguồn giá mới	5 → 4
Huấn luyện mô hình và mở ml_output/report.html	5 → 5
Tạo file mẫu hoặc đánh giá mô hình từ giao dịch đã chốt	5 → 6
Cài lại thư viện	5 → 7
Khi bật lịch, Windows kiểm tra lúc 8 giờ sáng và khi đăng nhập. Tác vụ chỉ cập nhật giá khi đến hạn.
Chuyển dữ liệu từ bản cũ
Nếu chuyển từ v3.2, v3.3 hoặc v4.0 sang thư mục mới, hãy dừng server, lịch cập nhật và tiến trình thu thập giá trước khi sao lưu. Giữ thư mục cũ đến khi kiểm tra xong. Nếu bản mới đã có dữ liệu, tránh chép đè.
- Cấu hình — Có thể dùng lại .env trên máy của bạn. Kiểm tra hai biến DSN nếu đã kết nối cơ sở dữ liệu. Để chương trình tự tạo lại .venv.
- Lịch sử giá — Chép cùng nhau data/market_history.sqlite3, các file SQLite đi kèm, data/market.json và data/market_review.csv nếu có.
- Phiếu kiểm định — Sao lưu cả thư mục backend/data/audits/.
- Dữ liệu từ v4.0 — Giữ riêng private/sales.csv và data/verified_extra.json nếu có. Không đưa hai file này lên Git.
- Lịch Windows — Các bản dùng chung tên ReTech-KHMT2-Market-24. Xem lịch bằng 5 → 3 → 1, gỡ lịch trỏ đến thư mục cũ bằng 5 → 3 → 3 rồi bật lại ở thư mục mới bằng 5 → 3 → 2.
Ghi chú cho nhóm phát triển
Vision và phiên kiểm định
Từ v4.1, KHMT2 dùng phần nhận diện máy, ngoại quan và pin của Quang trong backend/ai_engine/vision_auditor.py trên nhánh secondary. Phần chẩn đoán và định giá kế thừa từ v4.0. File vision_test.py ở bản tích hợp chỉ chứa chú thích.

Giao diện kiểm tra độ nét trước khi gửi ảnh đến Vision. Nếu Vision từ chối ảnh Giới thiệu, backend trả HTTP 422 kèm lý do và không tạo phiên. Nếu ảnh ngoại quan bị từ chối, backend dừng trước bước đọc pin, định giá, lưu phiếu và cấp QR. Người dùng có thể thay ảnh mà vẫn giữ các kết quả đo nếu phiên còn hiệu lực.

Khi test, thử gửi ảnh khác thay cho trang Giới thiệu hoặc thay một ảnh ngoại quan bằng ảnh đồ vật. Kiểm tra cả lý do từ chối lẫn dữ liệu giữ lại sau khi đổi ảnh. Vision vẫn có thể nhận diện sai.

Khi merge, cần đối chiếu thay đổi với Quang trước khi thay cả file vision_auditor.py. Hai nhánh từng xử lý khác nhau ở bước đo, lưu phiếu và báo giá. Giữ thứ tự kiểm tra ảnh bị từ chối trước khi kiểm tra các trường còn thiếu.
API và dữ liệu dùng chung
Xem tài liệu ở /docs, kiểm tra trạng thái server ở /health. Khi thay đổi tên hoặc kiểu dữ liệu, trao đổi với Quang về đầu ra AI và với Nhàng về giao diện, cách lưu vào PostgreSQL.
API	Dữ liệu cần lưu ý
POST /api/v1/device-session	Giữ phone_model, tách thêm device_model và storage_gb.
/api/v1/audit/measured	Nhận kết quả đo. Trường circular trong phản hồi gồm điểm, hướng xử lý, cảnh báo, chỉ số đo, chi phí, tác động môi trường và giá đối chiếu.
/api/v1/audits/{audit_id}	Tra cứu phiếu theo mã kiểm định.
GET /api/v1/retail-observations	Lấy dữ liệu cho kho giá tham khảo.
Dữ liệu đo có thể có thêm max_contacts, age_months, platform_hint, audio.spread_db, audio.harmonic_db, motion.gap_ms và focus_mode trên từng khung hình.

Backend đọc is_valid_phone_image và error_reason từ Vision, đồng thời hỗ trợ is_valid của bản cũ. Gemini phải trả giá trị đúng hoặc sai ở dạng boolean. Nếu hai cờ mâu thuẫn hoặc sai kiểu, backend trả HTTP 502. Chế độ chạy lại dữ liệu mẫu vẫn đọc được mẫu v4.0 thiếu cờ. Trường visual_brand là tùy chọn. Nếu không đọc được pin, giá trị trả về là null.
Lưu phiếu và kết nối PostgreSQL
Mặc định, ứng dụng dùng SQLite ở backend/data/audits/audit_store.sqlite3. Backend lưu phiếu, phiên, kết quả AI, dữ liệu phần cứng, thông tin định giá và các khoản khấu trừ trong cùng một transaction. Chi tiết identity, vision và dữ liệu bổ sung nằm trong khmt2_snapshots, tách khỏi phần tra cứu công khai. Phiếu có thể chứa dữ liệu nhạy cảm. Dùng một worker để quản lý phiên và QR tạm.

Để thử PostgreSQL, đặt RETECH_AUDIT_DSN trong .env trỏ đến database thử riêng rồi chạy lệnh dưới đây một lần.
.\.venv\Scripts\python.exe -m backend.init_stage
Schema khmt2_stage dùng cho thử nghiệm. Nhóm vẫn cần đối chiếu với thiết kế của Nhàng trước khi cập nhật DDL chính thức. Biến RETECH_PRICE_DSN dành riêng cho bảng giá, nên dùng tài khoản chỉ có quyền đọc public.phone_models và public.phone_prices.

Khi chạy thật từ menu, ứng dụng lấy giá thị trường và dùng bảng chuẩn để tra chi phí cùng hệ số CO₂. Để thử định giá trực tiếp từ bảng chuẩn, đặt AUDIT_MODE=real và PRICE_SOURCE=catalog rồi chạy lệnh dưới đây.
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8003
Đọc kết quả kiểm tra phần cứng
Tùy thiết bị, trình duyệt có thể ghi nhận số điểm chạm cùng lúc, độ dao động âm lượng, mức hài bậc hai so với âm chính, khoảng thời gian dài nhất giữa hai lần cảm biến báo độ nghiêng, chế độ lấy nét và độ thay đổi chi tiết giữa ba khung hình.

Một số kết quả cần kiểm tra thêm trước khi ghi nhận lỗi phần cứng.
- Âm thanh thu được phụ thuộc vào cả loa, mic và phòng thử. Chỉ số hài chưa được hiệu chuẩn để đo độ méo hài tổng (THD).
- Chế độ lấy nét và độ chi tiết của ảnh chưa đủ để xác nhận camera tự lấy nét tốt.
- Người dùng vẫn phải quan sát màn hình để xác nhận điểm chết.
Ứng dụng đối chiếu nền tảng trình duyệt và thương hiệu trên vỏ với model đọc từ ảnh Giới thiệu. Trên máy tính, trình duyệt có thể không cung cấp đủ thông tin nền tảng.

Ở chế độ thật, backend tạo mã băm cho bốn ảnh ngoại quan để nhận biết file đã dùng. Mỗi worker lưu tối đa 4.096 mã trong bộ nhớ, tối đa 24 giờ kể từ lần ghi đầu tiên. Tắt server sẽ xóa các mã này. Ảnh đã chỉnh sửa có thể lọt qua bước kiểm tra. Khi có cảnh báo, cần đối chiếu lại ảnh. Hệ thống không tự kết luận gian lận hay trừ giá vì cảnh báo này.
Điểm đánh giá và khả năng tái sử dụng
KHMT2 đang thử các quy tắc dưới đây. Nhóm chưa hiệu chuẩn điểm bằng kết quả kiểm tra của kỹ thuật viên.
Chỉ số	Cách tính
Sức khỏe thiết bị	Bắt đầu từ 100 điểm. Trừ lần lượt 0, 8 hoặc 22 điểm cho hạng A, B hoặc C. Mỗi điểm phần trăm pin hụt so với 100% trừ 0,4 điểm. Trừ 20 điểm nếu màn hình báo lỗi và 10 điểm nếu có cảnh báo linh kiện.
Khả năng tái sử dụng	70% điểm sức khỏe và 30% tỷ lệ phần trăm giữa giá đề xuất và giá tham chiếu.
Độ tin cậy	Lấy độ tin cậy của kết quả ngoại quan nhân 100, trừ 15 điểm cho mỗi cảnh báo. Điểm thấp nhất là 0.
Nếu thiếu thông tin pin hoặc phép đo chưa cho kết luận, ứng dụng để trống điểm sức khỏe và khả năng tái sử dụng. Khi đó nên kiểm tra thêm trước khi chọn dùng tiếp, bán lại, sửa chữa, thu hồi linh kiện hay tái chế. Việc thử các phương án trên trình duyệt không thay đổi phiếu đã lưu. Một điểm số riêng lẻ chưa đủ để quyết định loại bỏ thiết bị.

Nhóm lấy khối lượng máy từ thông số Apple cho iPhone 11 Pro, iPhone 13 và iPhone 14 Pro. Nếu tiếp tục sử dụng máy, lượng rác thải được trì hoãn tính bằng toàn bộ khối lượng thiết bị.

Khi data/khmt2_evidence.json có hệ số phát thải sản xuất đúng phiên bản máy, người dùng có thể nhập mức phát thải dự kiến của việc sửa chữa để so sánh. Trình duyệt tính phần chênh lệch tại chỗ. Ước tính này chưa tính vận chuyển và quá trình sử dụng, không dùng để cấp tín chỉ carbon.
Thử mô hình với giao dịch đã chốt
Giá cửa hàng niêm yết có thể khác giá người mua thực trả. Để so sánh hai mức giá, nhóm dùng riêng file private/sales.csv. Chọn 5 → 6 để tạo file mẫu. Chỉ nhập giao dịch đã chốt mà nhóm có quyền sử dụng và loại bỏ thông tin nhận dạng cá nhân.

Giữ nguyên dòng tiêu đề, mỗi giao dịch một dòng. Lưu file ở dạng UTF-8, phân cách bằng dấu phẩy và ghi giá theo số đồng nguyên.
Cột	Cách nhập
sale_id, sold_on	Mã ẩn danh duy nhất cho từng giao dịch và ngày bán theo dạng YYYY-MM-DD
phone_model, grade	Tên máy kèm dung lượng và hạng A, B hoặc C
battery_health	Tình trạng pin từ 0 đến 100
genuine, display_issue	Linh kiện chính hãng và lỗi màn hình. Với từng cột, ghi 1 nếu có, 0 nếu không
age_months	Tuổi máy từ 0 đến 240 tháng
market_vnd, sold_vnd	Giá tham chiếu tại thời điểm bán và giá bán thực tế trên cùng kênh
Sau khi thêm dữ liệu, chọn lại 5 → 6. Mỗi phiên bản máy cần ít nhất 60 giao dịch, phát sinh vào ít nhất 10 ngày khác nhau và trải dài tối thiểu 30 ngày. Dữ liệu được chia theo thời gian với tỷ lệ gần 80/20, tối thiểu 40 dòng để huấn luyện và 10 dòng để đánh giá.

Random Forest học tỷ lệ giữa giá bán thực tế và giá tham chiếu. Ứng dụng chỉ hiện thêm giá đối chiếu khi sai số tuyệt đối trung bình (MAE) thấp hơn cách dùng tỷ lệ trung bình, có thông tin tuổi máy, đủ tín hiệu và đầu vào nằm trong phạm vi dữ liệu đã học.

Mô hình chạy trong bộ nhớ và đọc lại dữ liệu khi file CSV thay đổi. Nếu chưa đủ giao dịch, ứng dụng vẫn định giá theo cách thông thường. Giá đối chiếu không bị trừ chi phí lần nữa và không thay thế giá chính trên phiếu.
Kiểm thử và bàn giao
Bản KHMT2 dùng requirements-khmt2.txt, trong đó đã có requirements-ml.txt. Giữ lại requirements.txt của nhóm. Nếu máy dùng proxy SOCKS, thư viện socksio đã có trong danh sách cài đặt của KHMT2.

Chọn 5 → 1 → 1 để chạy bộ test KHMT2. Nếu thiếu Node.js, chương trình chỉ chạy phần Python. Để chạy toàn bộ test Python trong dự án, dùng lệnh sau.
.\.venv\Scripts\python.exe -m pytest -q
Hai file test_vision41.py và test_vision_provider41.py mô phỏng phản hồi Gemini. Các trường hợp iPhone 14 Pro 128 GB và 256 GB dùng nguồn giá giả lập để kiểm tra khóa dung lượng và luồng định giá có ML. Các bài test này không xác nhận hạn mức Gemini hay tình trạng hàng tại cửa hàng.

Để chạy lại dữ liệu mẫu mà không gọi cửa hàng, chọn 3 → 1. Nếu cần chạy bằng lệnh, bỏ biến LIVE_REPLAY trong phiên PowerShell hiện tại trước khi khởi động.
Remove-Item Env:LIVE_REPLAY -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tests.test_khmt2_backend.start_demo --mode replay --market --port 8003
Các bài test trình duyệt trong tests/test_khmt2_backend/browser_*.py cần Playwright, Chromium và server chạy đúng chế độ.
Kết quả kiểm thử
Phiên bản	Python	Subtests	JavaScript
v4.1	161 đạt	22 đạt	11 đạt
v4.3	180 đạt	22 đạt	11 đạt
Bản v4.3 bổ sung 19 bài test cho menu. Ở v4.1, nhóm đã thử trên Linux với Python 3.12 và Chromium, bao gồm thay ảnh bị Vision từ chối mà vẫn giữ kết quả của 7 bước đo, tạo thẻ, tải PNG, tra cứu, cấp lại QR và tìm giá. Dữ liệu thiết bị, AI và cửa hàng trong các bài thử này là dữ liệu mẫu hoặc giả lập. Kết quả trên chưa xác nhận toàn bộ quy trình trên Windows, iPhone, với key Gemini thật và PostgreSQL của nhóm.
Chạy demo bằng Docker
docker build -t retech-khmt2 .
docker run --rm -p 127.0.0.1:8000:8000 retech-khmt2
Nếu chưa gắn volume, dữ liệu trong container sẽ mất khi container bị xóa.
Trước khi đẩy code
RUN.cmd không chạy lệnh Git. Giữ các script của nhóm trong scripts/ và đọc kỹ trước khi dùng vì 1.ps1 có thể gộp nhánh main, còn 3.ps1 có thể đẩy commit lên remote.

Trước khi push lên feat/khmt2-audit-engine, chạy git status và git diff --cached. Kiểm tra để tránh đưa key, chứng chỉ, dữ liệu cá nhân, phiếu thử hoặc môi trường ảo lên Git.
