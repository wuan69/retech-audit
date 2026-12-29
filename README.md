#Phần đã triển khai
- Tạo phiên kiểm định, khóa dòng máy và dung lượng theo kết quả nhận diện. Yêu cầu chụp lại khi Vision từ chối ảnh.
- Kiểm tra cảm ứng, màn hình, loa, mic, cảm biến, định vị và camera trên trình duyệt. Các phép đo chưa đủ dữ liệu được đánh dấu để kiểm tra lại.
- Thu thập giá máy cũ theo phiên bản, kết hợp dự đoán ML khi đủ điều kiện và liệt kê từng khoản khấu trừ.
- Lưu phiếu cùng kết quả AI, số đo và thông tin định giá. Tạo hộ chiếu xanh kèm QR, hiển thị ước tính CO₂ khi có dữ liệu.
#Kết quả kiểm thử
- Đạt. Chạy lại 5 ảnh mẫu của iPhone 13 128 GB cho kết quả hạng B, pin 68%, giá đề xuất 8.765.000 đồng.
- Đã mở được hộ chiếu qua QR và tra cứu lại phiếu. Đây là kết quả dùng dữ liệu mẫu.
#Việc còn lại
- Bổ sung giá và chi phí sửa chữa. Dữ liệu giá tham chiếu cho 16/25 phiên bản, trong đó 3 phiên bản có hệ số CO₂ (do chính Apple cung cấp).
- Thử lại bản đã ghép trên điện thoại thật với key Gemini và giá lấy trực tiếp từ cửa hàng. Đối chiếu giá đề xuất với chi phí sửa chữa thực tế.
- cần cào thêm data để đạt được hiệu quả cao nhất
Chạy thử trên Windows — Mở RUN.cmd, chọn 3 → 1 để thử 5 ảnh mẫu hoặc 5 → 1 → 1 để chạy bộ test KHMT2. Cần Node.js để chạy phần JavaScript.
