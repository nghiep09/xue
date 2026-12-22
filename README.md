# 学中文 · XueZhongWen V0.54

Ứng dụng học tiếng Trung offline bằng Python/Kivy, build Android bằng GitHub Actions.

## V0.54 — Từ vựng HSK và công ty điện tử

- Mục **Từ vựng HSK**: giữ nguyên 5.429 mục HSK1–6, các bài, mã ID, kết quả và dữ liệu HSK.
- Mục **Từ vựng công ty điện tử**: 506 mục (470 mục từ vocab_new.json + 36 thuật ngữ PE/điện tử bổ sung), 11 nhóm chủ đề, 41 bài học, mỗi bài 10–15 mục.
- Mỗi mục có chữ Hán, phồn thể, Pinyin, nghĩa, Hán Việt, 3 ví dụ (1 gốc và 2 ví dụ mở rộng theo mẫu câu công việc có cụm từ được biên soạn), 15 câu kiểm tra viết/lựa chọn và 3 nguồn câu luyện đọc lại. Khi học chọn độc lập 5 dạng câu và 1 câu đọc lại.
- Chữ phồn thể thiếu được bổ sung bằng chuyển đổi chữ Hán; 470 mục gốc và 470 ví dụ gốc được bảo toàn, chỉ cắt khoảng trắng thừa ở Pinyin. Những mục phồn thể có nghĩa tương tự được giữ để học cách dùng từ của công ty Đài Loan.
- Chạm vào từ để luyện 6 câu, hoặc học cả bài; kết quả mở cửa sổ riêng như V0.53. Giữ chức năng Flashcard, từ điển, yêu thích, ôn theo lịch, điểm từng từ/bài, thống kê, viết chữ, sao lưu. Mục Phát âm có thêm chủ đề công ty điện tử.
- Trả lời viết bằng giản thể/phồn thể có thể được chấp nhận nếu khớp đáp án chuyển đổi đã lưu. Luyện nói chấm độ khớp chữ Hán, không chấm thanh điệu thực tế.
- Thi luyện HSK chỉ dùng dữ liệu HSK. Các gói luyện nghe HSK vẫn giữ nguyên.
- Bộ từ Excel/cá nhân trước đây được chuyển vào **Hồ sơ → Bộ từ Excel / cá nhân**, không xóa dữ liệu học mà người dùng đã nhập. Các bài học khác đã nhập (nếu có) vẫn truy cập được từ mục Từ vựng.

## Cây thư mục dữ liệu

```
assets/
  vocab/
    HSK1.json ... HSK6.json
    company.json
  vocab_index.json
  listening/HSK1.json ... HSK7-9.json
  listening_sentences/HSK1.json ... HSK7-9.json
  listening_dialogues.json
  grammar.json
  vocab.json, sentences.json   # bộ mẫu cần cho chức năng Excel/cá nhân cũ
  NotoSansSC-Regular.otf, OFL.txt
  app_icon.png, startup.png, speaker.png, transparent.png
tests/fixtures/
  Grammar.xlsx, du_lieu_mau.xlsx
.github/workflows/build-apk.yml
```

`assets/vocab/company.json` là file dữ liệu công ty hoàn chỉnh; có thể chỉnh trực tiếp bằng UTF-8. ID bài có tiền tố COMPANY; mỗi từ có mã câu hỏi riêng, không trùng với HSK. `source_group` ghi nhóm nguồn (L01–L10, L11 bổ sung). Các câu được bổ sung là tài liệu học được biên soạn/generate theo mẫu, cần rà soát cách dùng thuật ngữ nội bộ khi áp dụng thực tế.

Sau khi chỉnh JSON, chạy `python vocab_repository.py` để tạo lại chỉ mục. GitHub Actions tự chạy lệnh này trước build. App chỉ đọc chỉ mục khi khởi động và tải đầy đủ bài tập theo gói người học chọn; cache giữ một gói tại một thời điểm.

## Cập nhật GitHub / lấy APK

1. Giải nén bản V0.54; đưa **nội dung** thư mục giải nén vào gốc repo cũ (nơi có main.py và buildozer.spec), gồm cả thư mục ẩn .github.
2. Nếu cập nhật bằng giao diện upload GitHub, các file bị loại bỏ bên dưới không tự biến mất; xóa đúng các đường dẫn cũ trong repo. Không xóa file HSK, font, dữ liệu nghe, ngữ pháp hoặc file tiến độ trên điện thoại.
3. Mở **Actions → Build Android APK → Run workflow**, chọn nhánh chứa V0.54.
4. Khi build thành công, tải artifact xuezhongwen-APK; giải nén để lấy APK. Nếu thất bại, tải Android-build-log để kiểm tra.
5. Cài cập nhật trên cùng thiết bị bằng APK có cùng khóa ký; không gỡ app nếu chưa sao lưu tiến độ. Package name/domain không thay đổi.

Chú ý: cấu hình hiện tại Android API 34, min API 24, arm64-v8a; TTS và micro sử dụng dịch vụ Android. Do môi trường hiện tại thiếu Kivy/Android, chưa chạy giao diện thật hoặc build APK trên GitHub. Đã chạy 75 kiểm thử Python thành công.

## Kiểm thử trên máy tính

```bash
python -m pip install -r requirements-desktop.txt
python vocab_repository.py
python -m unittest discover -s tests -v
python main.py
# Có Kivy và màn hình:
python tests/ui_smoke_v054.py
```

## File dọn bỏ khỏi bản V0.54

Các file dưới đây là hướng dẫn phiên bản cũ, ảnh chụp màn hình cũ hoặc logo không được tham chiếu bởi app. Bản V0.53 vẫn được giữ ở file ZIP riêng. Hai workbook mẫu chuyển sang tests/fixtures/ vì được dùng để kiểm thử, không cần đóng gói vào APK.

- `CAP_NHAT_GIAO_DIEN.md`
- `CAP_NHAT_HSK_CLASS.md`
- `GIAO_DIEN_MOI_V032.md`
- `GIAO_DIEN_MOI_V033.md`
- `HUONG_DAN_PHAT_AM_LUYEN_NGHE_V037.md`
- `HUONG_DAN_VIDEO_YOUTUBE_V035.md`
- `HUONG_DAN_YOUTUBE_TRONG_APP_V036.md`
- `NANG_CAP_V03.md`
- `NANG_CAP_V043.md`
- `NANG_CAP_V048.md`
- `NANG_CAP_V049.md`
- `NANG_CAP_V050.md`
- `NANG_CAP_V051.md`
- `NANG_CAP_V052.md`
- `NANG_CAP_V053.md`
- `SUA_LOI_NUT_LOA.md`
- `XUEZHONGWEN_V034.md`
- `assets/Grammar.xlsx`
- `assets/du_lieu_mau.xlsx`
- `assets/xuezhongwen_logo.png`
- `docs/01_vocabulary.png`
- `docs/02_result.png`
- `docs/03_sentence.png`
