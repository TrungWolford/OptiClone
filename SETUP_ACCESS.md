# Cấu hình quyền truy cập cho bài OptiBot

## 1. OpenAI Project

1. Đăng nhập OpenAI Platform và chọn hoặc tạo project dành riêng cho bài này. Kiểm tra project có quyền dùng API, File Search và model `gpt-5.4-mini`. [OpenAI model và quyền sử dụng](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
2. Tạo project API key. Tại thư mục dự án, sao chép file mẫu, mở `.env` bằng trình soạn thảo và điền khóa vào `API_KEY`. [Trang tạo API key](https://platform.openai.com/api-keys)

   ```powershell
   Copy-Item .env.example .env
   ```

3. Nếu đã có vector store dành riêng cho bài, lấy ID dạng `vs_...` trong cùng project và điền vào `VECTOR_STORE_ID`. Nếu chưa có, để trống và báo tôi có thể tạo qua API, hoặc chạy `python main.py --create-store` sau khi cài thư viện. Lệnh in ra ID để điền vào `.env`. [Mục Vector stores](https://platform.openai.com/storage/vector_stores)
4. Báo lại qua chat rằng bạn **đã cấu hình `.env`** và tôi có thể chạy upload thật hay chưa. Giữ khóa trong `.env` hoặc GitHub Secrets. Bạn có thể chia sẻ ID vector store qua chat nếu cần.

## 2. GitHub Actions

1. Repo hiện tại được trỏ tới `TrungWolford/OptiClone`. Xác nhận dùng repo đó và cho biết có thể push vào nhánh mặc định hay bạn muốn tự push. Nếu đổi repo, gửi URL và tên nhánh đích.
2. Trong **Settings → Secrets and variables → Actions**, tạo secret `OPENAI_API_KEY` và variable `OPENAI_VECTOR_STORE_ID` với giá trị tương ứng từ bước 1. [Hướng dẫn GitHub Secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
3. Sau khi workflow lên nhánh mặc định, mở **Actions → Daily knowledge index → Run workflow** để chạy thử. Gửi URL của lần chạy hoặc báo tôi có quyền chạy và kiểm tra. Lịch tự động chạy hằng ngày lúc 03:23 giờ Việt Nam. [Trang workflow](https://github.com/TrungWolford/OptiClone/actions/workflows/daily-index.yml)

## 3. OptiSigns Trial và ảnh Playground

1. Mở hoặc đăng nhập trial OptiSigns bằng tài khoản của bạn, chat với OptiBot và ghi lại một ví dụ về cách bot trả lời. Có thể gửi ảnh hoặc nội dung đoạn chat để tôi đối chiếu hành vi. [OptiSigns](https://www.optisigns.com/)
2. Khi dữ liệu đã upload xong, mở OpenAI Playground trong cùng project. Chọn Responses, chọn `gpt-5.4-mini`, dán nguyên văn nội dung file instructions và thêm **File Search** với vector store ở bước 1. [Instructions](assistant_prompt.txt) · [OpenAI Playground](https://platform.openai.com/playground) · [File Search](https://developers.openai.com/api/docs/guides/tools-file-search)
3. Hỏi **How do I add a YouTube video?**. Chụp một ảnh thấy cả câu hỏi, câu trả lời và dòng `Article URL:` trỏ đến bài YouTube. Lưu ảnh tại `docs/playground-youtube.png` hoặc đính kèm vào chat để tôi đưa vào README. [Bài YouTube gốc](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns)
