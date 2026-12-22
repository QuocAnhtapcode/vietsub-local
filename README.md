# vietsub-local

**Phụ đề Việt** là ứng dụng Windows tự tạo phụ đề tiếng Việt cho phim tiếng Nhật và tiếng Anh. Máy nghe phim, chép lời, soạn hồ sơ nhân vật để bạn duyệt, dịch, rồi đóng phụ đề vào phim. Tất cả chạy trên máy của bạn, phim không được gửi đi đâu.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/interface-dark.png">
  <img alt="Màn sửa phụ đề" src="docs/interface.png">
</picture>

- **Phim gốc không bị đổi.** Hình và tiếng được sao chép nguyên vẹn sang bản mới.
- **Tự nhận ngôn ngữ** và chọn model chép lời phù hợp.
- **Bạn duyệt trước khi dịch.** Xưng hô giữa các nhân vật là phần máy hay sai nhất, nên máy luôn dừng lại để bạn kiểm tra.
- **Tự lưu.** Đóng ứng dụng lúc nào cũng mở lại làm tiếp được.

**Mục lục:** [Cài đặt](#cài-đặt) · [Hướng dẫn sử dụng](#hướng-dẫn-sử-dụng) · [Câu hỏi thường gặp](#câu-hỏi-thường-gặp) · [Kiến trúc hệ thống](#kiến-trúc-hệ-thống) · [Kết quả đo](#kết-quả-đo) · [Phát triển](#phát-triển)

---

## Cài đặt

### Máy cần có

| | |
|---|---|
| Hệ điều hành | Windows 64-bit, đã chạy thử trên Windows 11 |
| Card đồ họa | NVIDIA có 8 GB bộ nhớ, trình điều khiển mới. Ứng dụng được phát triển trên RTX 4060 Laptop |
| Ổ đĩa | Khoảng 22 GB: model 16 GB, còn lại là thư viện và công cụ. Thêm 14,4 GB nếu dùng Gemma 4 26B |
| Python | Bản 3.13, 64-bit, cài kèm Tk (bộ cài của python.org có sẵn) |
| Visual C++ | [Bản Redistributable x64](https://aka.ms/vs/17/release/vc_redist.x64.exe). Nhiều máy đã có sẵn, `setup.cmd` sẽ báo nếu thiếu |

### Các bước

1. Cài những thứ trong bảng trên.
2. Tải mã nguồn về một thư mục.
3. Chạy `setup.cmd`. Tệp này tự cài thư viện Python, tải llama.cpp, FFprobe, phông chữ và các model cần thiết, tổng cộng khoảng 17 GB. Thứ gì máy đã có thì bỏ qua, nên nếu bị ngắt giữa chừng thì chỉ cần chạy lại, riêng tệp đang tải dở phải tải lại từ đầu.
   Bộ cài hỏi có tải **Gemma 4 26B** (tùy chọn dịch nâng cao, 14,4 GB) hay không. Bấm **C** để tải, **K** để bỏ qua. Bộ cài tự tải nếu bạn không chọn trong 20 giây.
4. Chạy `run.cmd` để mở ứng dụng.

Sau khi cài xong, ứng dụng chạy được khi ngắt mạng.

---

## Hướng dẫn sử dụng

Nhấp đúp `run.cmd`. Trình duyệt tự mở trang làm việc. Giữ cửa sổ đen mở trong lúc dùng, khi xong nhấn **Ctrl+C** trong cửa sổ đó.

### Bốn bước làm phụ đề

Trang luôn có **một nút chính** cho việc cần làm tiếp theo.

**1. Chọn phim.** Bấm **Chọn phim** rồi mở tệp. Nếu phim có nhiều luồng tiếng mà máy không tự chọn được, một ô chọn luồng sẽ hiện cạnh nút chính. Biết trước vài điều về phim thì ghi vào **Ghi chú về phim**, ví dụ "Irene là em của Cornelia".

**2. Tạo phụ đề.** Máy nhận ngôn ngữ, chép lời rồi soạn **Hồ sơ phim**. Một phim 2 giờ mất khoảng 3 đến 5 phút.

**3. Duyệt và dịch.** Đọc hồ sơ và sửa chỗ sai trước khi bấm:
- Ai là ai, quan hệ ra sao.
- Từng người tự xưng là gì và gọi người khác là gì. Phần này ảnh hưởng tới cả phim.
- Các câu máy hỏi ở khung **Nên xác nhận**. Câu nào nhắc tới một cảnh thì bấm nút **▶** trong câu đó để tới và nghe ngay.

Dịch là bước lâu nhất, từ nửa giờ đến hơn một giờ tùy số câu. Bạn có thể để máy chạy và quay lại sau.

Máy làm **từng bước một**. Khi một bước đang chạy, tạm dừng hoặc bị lỗi, bạn chưa mở được phim hay bản khác. Hãy chờ xong, hoặc bấm **Hủy bước này**:

| Hủy khi đang | Phần bị xóa | Trang quay về |
|---|---|---|
| Chép lời | Phần lời đã chép | Phim vừa chọn |
| Soạn hồ sơ | Hồ sơ đang soạn | Danh sách lời gốc |
| Dịch | Các câu vừa dịch | Hồ sơ bạn đã duyệt |
| Dịch lại, chép lại | Bản mới đang làm | Bản bạn mở trước đó |
| Xuất phim | Tệp đang xuất dở | Danh sách câu |

**Tạm dừng** giữ lại phần đã dịch và trả bộ nhớ GPU cho máy, khi nào cần thì **Tiếp tục**.

**4. Xuất.** Xem và sửa câu nếu cần, rồi bấm **Xuất**:

| Định dạng | Khi nào dùng |
|---|---|
| Phim MP4 | Xem được trên hầu hết máy. Trình phát quyết định kiểu chữ |
| Phim MKV | Giữ đúng phông, màu và vị trí chữ bạn chọn |
| Tệp phụ đề | Chỉ lấy SRT hoặc ASS, không kèm phim |

Có thể xuất tiếng Việt, lời gốc hoặc cả hai. Phim nằm trong thư mục `output`, tệp phụ đề rời nằm trong thư mục tải xuống của trình duyệt.

### Sửa câu

| Muốn | Làm |
|---|---|
| Sửa bản dịch | Bấm vào ô tiếng Việt và gõ |
| Sửa lời gốc | Bấm vào dòng lời gốc |
| Nghe lại một câu | Bấm mốc thời gian của câu |
| Đổi thời gian | Sửa hai ô giờ phía trên danh sách, mũi tên lên xuống đổi 0,1 giây |
| Tách, gộp, thêm, dịch lại, xóa | Các nút cùng thanh đó, áp dụng cho câu đang chọn |
| Chỉ xem câu đáng ngờ | Đánh dấu **Cần kiểm tra** |

- Câu bạn sửa tay sẽ tự **khóa**, dịch lại cả đoạn không làm mất.
- Mọi chỉnh sửa tự lưu vào một bản riêng. Bản máy tạo ra vẫn còn trong danh sách **Phim đã làm**.
- Một câu có hai ô **Chữ hiện trên phim** và **Bản dịch đầy đủ** nghĩa là máy đã rút gọn cho kịp đọc. Hãy so hai ô, vì câu rút gọn có thể mất ý.

### Câu cần kiểm tra

Thiếu một câu đỡ hại hơn hiện một câu sai. Vì vậy câu nào máy gắn nhãn **cần kiểm tra** thì mặc định **bị bỏ**: không hiện trên phim và không được xuất. Trong danh sách, câu đó có viền nét đứt.

| Nhãn | Nghĩa là |
|---|---|
| Nghe không chắc | Máy chép lời gần như phải đoán. Câu này cũng không được dịch |
| Lặp câu trước | Lời gốc giống hệt câu ngay trước. Câu này cũng không được dịch |
| Đọc không kịp | Bản dịch quá dài so với thời gian hiện |
| Chưa dịch được, Thiếu bản dịch | Model không trả lời được câu này |
| Lời gốc đã sửa, nên dịch lại | Bản dịch không còn khớp với lời gốc |

- **Muốn dùng câu nào**, đánh dấu **Dùng câu này** ở câu đó. Câu chưa dịch sẽ được dịch ngay.
- **Muốn xem riêng các câu này**, đánh dấu **Cần kiểm tra** phía trên danh sách.
- Câu bạn tự gõ và câu mở từ tệp SRT luôn được dùng.

### Phím tắt

| Phím | Việc |
|---|---|
| Ctrl+Space | Phát hoặc dừng, kể cả khi đang gõ |
| Alt+R | Phát lại câu đang chọn |
| Ctrl+Enter | Xong câu này, sang câu sau |
| Alt+↑ / Alt+↓ | Câu trước, câu sau |
| Alt+[ / Alt+] | Đặt lúc bắt đầu, kết thúc tại vị trí đang phát |
| Alt+S / Alt+M / Alt+N | Tách câu, gộp câu sau, thêm câu |
| Alt+F | Tách chữ hiện trên phim khỏi bản dịch đầy đủ |
| Ctrl+Z / Ctrl+Y | Hoàn tác, làm lại |
| Ctrl+S | Lưu ngay |

### Mục Tùy chọn

Mọi thứ đã đặt sẵn, chỉ đổi khi kết quả chưa như ý.

- **Ngôn ngữ phim:** chọn tay khi máy nhận sai.
- **Giao diện:** Theo máy, Sáng hoặc Tối. Nút mặt trăng, mặt trời ở góc phải đổi nhanh giữa hai kiểu.
- **Dịch bằng:** Gemma 4 12B là mặc định. Gemma 4 26B là tùy chọn nâng cao và cho bản dịch tốt hơn 12B trong các lần thử của dự án. Nếu chưa tải, chạy lại `setup.cmd`. Hy-MT3 nhanh hơn 12B khoảng 3 lần, với phim Anh chất lượng gần ngang, với phim Nhật kém hơn rõ.
- **Temperature:** thấp thì bám câu gốc, cao thì câu đa dạng hơn nhưng dễ thêm ý.
- **Dịch lại từ câu … đến …:** dùng sau khi sửa hồ sơ hoặc đổi model. Máy bỏ qua câu đã khóa và câu nghe không chắc, rồi cho bạn so bản cũ và bản mới trước khi chọn.
- **Mở tệp phụ đề SRT:** dịch phụ đề Nhật hoặc Anh có sẵn, không cần phim.
- **Làm cả thư mục:** tự xếp hàng mọi phim MP4 chưa có phụ đề trong một thư mục. Mỗi phim vẫn dừng ở bước duyệt hồ sơ. Duyệt được khi cả hàng đợi đã xong.
- **So sánh model chép lời:** chạy nhiều model trên một phim rồi xem chúng nghe khác nhau ở đâu.

### Văn phong riêng

Muốn mọi phim mới dịch theo văn phong của bạn, viết văn phong đó vào một tệp đặt cạnh `run.cmd`:

- `style-ja.txt` cho phim Nhật
- `style-en.txt` cho phim Anh

Ví dụ: `trang trọng, câu ngắn, giữ nguyên thuật ngữ chuyên ngành`. Git bỏ qua hai tệp này.

---

## Câu hỏi thường gặp

**Dữ liệu của tôi nằm ở đâu?** Mỗi phim có một thư mục trong `projects`, gồm `project.json` và các tệp SRT. Nội dung là văn bản thuần, muốn sao lưu thì chép cả thư mục.

**Đang chạy mà tắt máy thì sao?** Mở lại, trang tự đưa bạn về bước đang dở. Bấm **Tiếp tục** hoặc **Hủy bước này**. Bước dịch chạy tiếp từ nhóm câu đã lưu. Bước chép lời phải chạy lại từ đầu.

**Báo lỗi không nạp được model.** Thường do thiếu bộ nhớ GPU. Đóng game, trình duyệt nhiều tab hoặc ứng dụng AI khác rồi bấm **Tiếp tục**.

**Trình duyệt không phát được phim.** Bạn vẫn chép lời, dịch và xuất bình thường.

**Phim bị bỏ qua khi làm cả thư mục.** Phim đã có luồng phụ đề, không phải MP4, hoặc có nhiều luồng tiếng không rõ ngôn ngữ. Dòng thông báo trong **Tùy chọn** cho biết phim nào cần mở tay.

**Phim thiếu vài câu thoại.** Đó là các câu cần kiểm tra, mặc định bị bỏ. Xem [Câu cần kiểm tra](#câu-cần-kiểm-tra) để thêm lại.

**Bản dịch sai xưng hô khắp phim.** Sửa hồ sơ phim rồi dùng **Dịch lại** cho cả phim trong **Tùy chọn**.

---

## Kiến trúc hệ thống

Ứng dụng gồm một máy chủ Python chỉ nghe trên `127.0.0.1` và một trang web không dùng framework. Model AI chạy trong tiến trình con, mỗi lúc một model, vì 8 GB bộ nhớ GPU không đủ cho hai model cùng lúc. Tiến trình con kết thúc thì bộ nhớ GPU được trả lại.

### Luồng xử lý

```mermaid
flowchart TD
    A["Phim gốc · chỉ đọc"] --> B["FFmpeg · tách tiếng"]
    B --> C["Silero VAD · tìm đoạn có tiếng người"]
    C --> D["Whisper turbo · nhận tiếng Nhật hay Anh"]
    D --> E["Whisper · chép lời và lấy mốc thời gian"]
    E --> F["Lọc câu bịa, cắt thành câu phụ đề"]
    F --> G["Gemma 4 · soạn hồ sơ phim"]
    G --> H{{"Bạn duyệt hồ sơ"}}
    H --> I["Gemma 4 hoặc Hy-MT3 · dịch"]
    I --> J{{"Bạn xem và sửa câu"}}
    J -->|Dịch lại đoạn| I
    J --> K["FFmpeg · đóng phụ đề"]
    A -->|Sao chép nguyên hình và tiếng| K
    K --> L["MP4 · MKV"]
    J --> M["SRT · ASS"]
```

### Cấu trúc thư mục

```text
backend/
  server.py         Máy chủ HTTP, điểm khởi chạy
  session.py        Phim đang mở, hộp chọn tệp, xuất phim
  projects.py       Hàng đợi, phiên bản, duyệt hồ sơ, theo dõi thư mục
  cues.py           Kiểm tra danh sách câu, quyết định câu nào lên phim
  languages.py      Các ngôn ngữ nguồn
  runtime.py        Đường dẫn và tiến trình con
  download.py       Tải mọi thứ còn thiếu, setup.cmd gọi tệp này
  tools.py          Phiên bản và mã SHA-256 của llama.cpp, FFprobe, phông chữ
  speech/           Từ âm thanh tới câu có mốc thời gian
    models.py         Danh mục model chép lời
    recognize.py      Tách tiếng, gọi và theo dõi worker
    worker.py         Tiến trình con giữ model Whisper
    voice.py          Tìm đoạn có tiếng người
    listeners.py      Chạy Whisper, nhận ngôn ngữ
    cleaning.py       Lọc câu bịa, chuỗi lặp, âm thanh không lời
    timing.py         Cắt chữ thành câu phụ đề
    evaluate.py       So sánh các bản chép lời
  translation/      Từ lời gốc tới tiếng Việt
    models.py         Danh mục model dịch
    llama.py          Khởi động và gọi llama-server
    prompts.py        Chỉ dẫn cho model, văn phong, khuôn hồ sơ
    script.py         Chia lời thoại, kiểm tra câu trả lời
    sheet.py          Soạn hồ sơ phim
    translators.py    Gemma 4 và Hy-MT3
  video/            Đọc phim và đóng phụ đề
    ffmpeg.py         Tìm và chạy FFmpeg, FFprobe
    subtitles.py      Tạo ASS, SRT, tìm phông
    export.py         Xuất phim và đoạn xem thử
web/
  index.html        Toàn bộ trang và các hộp thoại
  core.js           Trạng thái chung và hàm nhỏ
  theme.js          Giao diện sáng và tối
  player.js         Trình phát và chữ trên phim
  cues.js           Danh sách câu: sửa, thời gian, hoàn tác, phím tắt
  subtitles.js      Đọc và ghi tệp phụ đề
  sheet.js          Ô hồ sơ phim
  session.js        Kết nối máy chủ, phim đang mở
  options.js        Ngôn ngữ, model, Temperature
  jobs.js           Hàng đợi, tự lưu, nút chính của từng bước
  export.js         Hộp xuất phim
  evaluate.js       Hộp so sánh model
  app.css, export.css
  seat.svg          Hình ghế, dùng cho các bước và tiến độ
  fonts/            Phông Archivo, đi kèm để chạy được khi ngắt mạng
tests/              Kiểm thử, chia theo các phần của backend
```

Các thư mục `data`, `output`, `projects`, `models`, `tools`, `venv` chỉ nằm trên máy, không vào Git.

### Chép lời

1. **Chọn luồng tiếng.** Ưu tiên luồng ghi là tiếng Nhật, rồi tới tiếng Anh. Không rõ thì hỏi người dùng.
2. **Tìm tiếng người.** Silero VAD chấm điểm từng 32 mili giây. Trạng thái nhớ được đặt lại mỗi 10 giây, vì sau vài phút tiếng ồn dày nó kẹt ở mức "không có ai nói" và làm mất cả đoạn phim sau.
3. **Nhận ngôn ngữ.** Whisper large-v3-turbo nghe 12 đoạn rải khắp phim. Chỉ kết luận tiếng Anh khi điểm cao hơn gấp đôi tiếng Nhật, vì tiếng ồn và nhạc cho điểm cả hai.
4. **Chép lời.** whisper-ja 1.5B cho tiếng Nhật, large-v3-turbo cho tiếng Anh, nghe từng đoạn liền mạch tối đa 28 giây. Đoạn bị lặp chữ được nghe lại một lần với điều kiện cấm lặp.
5. **Lọc.** Bỏ câu Whisper hay bịa khi gặp tiếng ồn ("Thanks for watching"), chuỗi lặp, âm thanh không có lời, và tiếng đáp ngắn không có ai nói gần đó. Câu nghe không chắc được giữ trong danh sách, nhưng mặc định không được dịch và không lên phim.
6. **Cắt câu.** Cắt ở khoảng lặng trên 1 giây, câu không hiện quá 6 giây. Câu tiếng Anh không quá 84 ký tự và được giữ trên màn hình đủ lâu để đọc.

### Hồ sơ phim và dịch

Gemma 4 đọc lời thoại và điền một khuôn JSON cố định gồm bối cảnh, nhân vật, xưng hô, tên riêng và những điều cần hỏi. Không câu nào được dịch trước khi người dùng duyệt hồ sơ.

| Model | Cách dùng | Temperature |
|---|---|---|
| **Gemma 4 12B** QAT Q4_0 (mặc định) | Đọc hồ sơ và lời thoại cả phim, dịch 16 câu mỗi lượt, trả về JSON theo mã câu nên không lệch dòng | 0,2 |
| **Gemma 4 26B** QAT Q4_0 (tùy chọn nâng cao) | Dịch theo lô 16 câu như bản 12B. Đây là model MoE, phần không vừa bộ nhớ GPU nằm trong RAM | 0,2 |
| **Hy-MT3 7B** Q4_K_M | Đọc hồ sơ, 8 câu trước đã dịch và 3 câu sau, theo mẫu chính thức của model | 0,15 |

- **Câu nghe không chắc hoặc lặp câu trước** không được đưa cho model đọc, kể cả khi soạn hồ sơ, để khỏi kéo sai ý các câu khác.
- **Văn phong** của phim Nhật được Gemma đọc ngay sau các câu cần dịch. Đặt trước cả kịch bản thì tác dụng yếu hơn. Phim Anh không cần vì thử không thấy lợi.
- **Phim dài** hơn khoảng 13.000 token được chia thành các phần chồng lên nhau, mỗi phần vẫn thấy lời thoại trước và sau nó.
- **Câu hỏng** (thiếu, còn nguyên lời gốc, model từ chối) được gửi lại với ít câu hơn. Vẫn hỏng thì giữ nguyên và đánh dấu.
- **Thời gian hiện** được kéo dài vào khoảng lặng sau lời nói cho đủ đọc bản dịch: ít nhất 1 giây, thêm tối đa 2 giây, không quá 7 giây và luôn dừng trước câu sau 0,1 giây.
- **Câu vẫn quá dài** sau khi kéo dài mới được rút gọn ở một lượt riêng, bản đầy đủ vẫn được giữ.
- **Mốc thời gian** không bao giờ đi qua model dịch.

### Xuất phim

| | MP4 | MKV |
|---|---|---|
| Phụ đề | `mov_text` | ASS |
| Kiểu chữ | Do trình phát | Phông đính kèm, đúng thiết lập |
| Hình, tiếng, phụ đề có sẵn | Sao chép, không mã hóa lại | Sao chép, không mã hóa lại |

Bản mới được tạo trong thư mục tạm rồi kiểm tra thời lượng, codec, số luồng và phông trước khi chuyển sang thư mục đích. Trùng tên thì thêm số, không ghi đè. Chỉ đoạn xem thử 30 giây là được mã hóa lại.

### Dữ liệu của một phim

`project.json` giữ đường dẫn phim, model đã dùng, hồ sơ, tiến độ và danh sách câu:

| Trường | Ý nghĩa |
|---|---|
| `a`, `b` | Bắt đầu và kết thúc, tính bằng mili giây |
| `ja` | Lời gốc. Tên trường giữ nguyên cho cả phim tiếng Anh |
| `full` | Bản dịch đầy đủ |
| `vi` | Chữ hiện trên phim |
| `conf` | Độ tin cậy khi nghe, dưới -1 là không chắc |
| `locked` | Câu đã khóa |
| `keep` | Câu cần kiểm tra mà người dùng đã thêm vào phim |
| `warning` | Lý do cần kiểm tra do bước dịch ghi lại |

`sub.vi.srt` và `full.vi.srt` chỉ gồm câu có trên phim, còn `sub.ja.srt` đủ mọi câu máy nghe được. Câu nào lên phim do `in_film` trong `cues.py` và `issue` trong `cues.js` quyết định, hai bên phải giống nhau.

Một phim đi qua các trạng thái: `queued` → `running` → `review` (chờ duyệt hồ sơ) → `queued` → `running` → `done`. Ngoài ra có `paused` và `error`, cả hai đều tiếp tục được.

Bốn trạng thái `queued`, `running`, `paused`, `error` là **bước đang dở**. `projects.py` từ chối mở phim khác hay bắt đầu việc mới khi còn bước đang dở, nên tab thứ hai cũng không vượt qua được. Ngoại lệ là dịch lại từng câu của phim đang mở, các câu này xếp hàng được. Hủy thì `undo` đưa phim về điểm gần nhất người dùng đã duyệt hoặc đọc được.

Mỗi thư mục `projects` chỉ do một bản ứng dụng giữ. Mở `run.cmd` lần hai sẽ đưa về trang đang chạy.

### Bảo mật

- Máy chủ chỉ nghe trên `127.0.0.1`, cổng ngẫu nhiên, đường dẫn có chuỗi bí mật đổi theo mỗi lần mở.
- Yêu cầu phải có `Host` và `Origin` đúng, nên trang web khác không gọi được.
- Trang chặn mọi tài nguyên từ bên ngoài bằng Content-Security-Policy. Nhật ký không ghi tên phim.
- `llama-server` chạy ngoại tuyến, có mã truy cập riêng cho mỗi lần chạy.

---

## Kết quả đo

Đo trên RTX 4060 Laptop, tháng 12/2026. Điểm dịch do AI chấm giấu tên model, chưa có người chấm, và mỗi ngôn ngữ chỉ đo trên một phim, nên chỉ dùng để tham khảo.

| | Phim Nhật, 150 phút | Phim Anh, 95 phút |
|---|---|---|
| Chép lời | 3 phút 58 giây, 515 câu | 1 phút 49 giây, 1.903 câu |
| Gemma 4 12B | 75 và 78 câu dùng được trên 100 (hai lượt chấm) | 81 trên 84 |
| Hy-MT3 | 59 và 55 câu dùng được trên 100 (hai lượt chấm, bộ câu khác) | 79 trên 84 |
| Tốc độ dịch của Gemma 4 12B | Khoảng 2 giây mỗi câu | Khoảng 3 giây mỗi câu |

- Trên cùng bộ 100 câu tiếng Nhật, Gemma 4 12B có 79 và 84 câu dùng được, Hy-MT3 có 59 và 55.
- Temperature 1,0 cho kết quả kém hơn 0,2 với Gemma 4 12B.
- Nhận ngôn ngữ đúng trên 16/16 phim thử: 14 phim Nhật, 2 phim Anh.

<details>
<summary>Vì sao chọn whisper-ja 1.5B cho tiếng Nhật</summary>

So năm model trên cùng phim 150 phút. Chưa có bản chép tay nên bảng chỉ cho biết các model giống nhau đến đâu, không phải độ chính xác. Bốn model sau không còn trong ứng dụng.

| Model | Câu | Bắt được phần chung | Được model khác xác nhận | Thời gian |
|---|---|---|---|---|
| **whisper-ja 1.5B** | 515 | 83,6% | 38,5% | 3:57 |
| Whisper large-v3 | 410 | 69,2% | 55,9% | 4:53 |
| Whisper large-v2 | 562 | 60,9% | 29,7% | 6:32 |
| Qwen3-ASR 1.7B | 493 | 60,7% | 46,0% | 3:46 |
| anime-whisper | 368 | 54,7% | 49,9% | 3:38 |

Muốn đo độ chính xác thật: mở một bản chưa dịch, nghe và sửa đúng lời gốc khoảng 10 phút, rồi chọn bản đó làm đáp án trong **So sánh model chép lời**.

</details>

---

## Phát triển

```bat
venv\Scripts\python.exe -B -m unittest discover -s tests
ruff check . && ruff format --check .
```

Bài kiểm thử dùng dữ liệu giả lập, không cần GPU, phim hay model. [Ruff](https://docs.astral.sh/ruff/) cài riêng, cấu hình nằm trong `pyproject.toml`.

| Muốn | Sửa ở |
|---|---|
| Thêm model chép lời dạng CTranslate2 Whisper | Một mục trong `backend/speech/models.py` |
| Nâng phiên bản llama.cpp hoặc FFprobe | Địa chỉ và mã SHA-256 trong `backend/tools.py` |
| Thêm model dịch | `backend/translation/models.py`, và một lớp trong `translators.py` nếu cách gọi khác |
| Đổi chỉ dẫn dịch hoặc khuôn hồ sơ | `backend/translation/prompts.py` |
| Đổi màu giao diện | Các biến màu ở đầu `web/app.css`, mỗi màu có một giá trị sáng và một giá trị tối |
| Thêm ngôn ngữ nguồn | `backend/languages.py`, `speech/models.py`, bộ lọc trong `speech/cleaning.py`, chỉ dẫn trong `prompts.py`, và `web/options.js` |

| Biến môi trường | Công dụng |
|---|---|
| `LLAMA_SERVER` | Đường dẫn tới `llama-server.exe` khác |
| `SUB_PROJECTS` | Thư mục dự án khác, dùng khi thử nghiệm |

## Giấy phép

Mã nguồn của ứng dụng theo [giấy phép MIT](LICENSE). Các model, công cụ và phông chữ dưới đây không thuộc giấy phép này.

Ứng dụng dùng [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [llama.cpp](https://github.com/ggml-org/llama.cpp), [FFmpeg](https://ffmpeg.org), [whisper-ja 1.5B](https://huggingface.co/TransWithAI/whisper-ja-1.5B-ct2), [Whisper large-v3-turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo), [Gemma 4](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf) và [Hy-MT3](https://huggingface.co/tencent/Hy-MT3-7B-GGUF). Giao diện dùng phông [Archivo](https://github.com/Omnibus-Type/Archivo) theo giấy phép SIL Open Font License, kèm trong `web/fonts`. Mỗi dự án có giấy phép riêng.
