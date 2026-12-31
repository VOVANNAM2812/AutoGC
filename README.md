# Grow Castle Auto cho BlueStacks 5 (hỗ trợ cả LDPlayer 9)

Tool Python đọc màn hình Grow Castle để đánh wave tiếp theo, Skip 30 hoặc Replay, kích hoạt kỹ năng đã hồi, tự nâng cấp Hero hoặc Tháp bằng kim cương và xem quảng cáo thưởng vàng. Với `--auto-captcha`, auto play tự thử giải CAPTCHA rồi tiếp tục khi nhận ra màn game đã trở lại. Tool mặc định chạy cho **BlueStacks 5** (kể cả cài ổ đĩa tùy chỉnh và chạy nhiều cửa sổ **Multi-Instance** cùng lúc) và vẫn giữ tương thích với **LDPlayer 9**.

## Giao diện ứng dụng Windows

Sau khi cài đặt theo mục 1, nhấp đúp **`start_gui.bat`** để mở giao diện, hoặc chạy:

```powershell
.\.venv\Scripts\python.exe desktop_app.py
```

Giao diện dùng Tkinter đi kèm Python, không cần cài thêm thư viện giao diện.

Ảnh đại diện nằm trong `assets/autugc-icon.png`; biểu tượng Windows nhiều kích thước nằm trong `assets/autugc-icon.ico`. Ứng dụng hiển thị biểu tượng ở thanh bên, tiêu đề cửa sổ và thanh tác vụ. Giữ thư mục `assets` cùng mã nguồn khi sao chép ứng dụng.

Chạy `./create_shortcut.ps1` trong PowerShell để tạo lối tắt **AutuGC.lnk** ngay trong thư mục dự án với biểu tượng riêng. Nhấp đúp lối tắt để mở ứng dụng. Nếu chuyển dự án sang thư mục khác, chạy lại script để cập nhật đường dẫn của lối tắt.

1. Chọn **BlueStacks 5** hoặc **LDPlayer 9**, bấm **Quét giả lập**, rồi chọn instance bên trái. Quét chỉ đọc danh sách/config/cửa sổ, không gửi thao tác vào game. Nếu không thấy giả lập, mở tab **Kết nối nâng cao** để chọn tên instance, chỉ số hoặc serial và đường dẫn ADB/config/ldconsole. LDPlayer mặc định tìm console ở `D:\LDPlayer\LDPlayer9\ldconsole.exe`; chọn đường dẫn khác nếu cần.
   Với **LDPlayer 9**, bấm **Mở LDPlayer & vào game** bên dưới nút Quét giả lập để mở instance đang chọn, chờ Android/ADB sẵn sàng rồi mở Grow Castle. Nếu instance đã mở thì dùng ngay, không khởi động lại. **Tự chọn cửa sổ** dùng instance **0**; khi có nhiều instance, chọn rõ chỉ số hoặc serial dạng `emulator-5554`. Game phải được cài sẵn trên instance đó. Tiến trình hiện trong nhật ký; nút **Bắt đầu** chạy auto riêng sau khi game tải xong. Đóng ứng dụng sẽ hủy phần chờ mở game, giữ LDPlayer đã mở. Nút mở game chỉ bật khi chọn LDPlayer và không mở game lại trên instance đang có phiên auto.
2. Chọn **Wave**, **Replay 100%** hoặc **Skip 10/20/30**; bật/tắt quảng cáo, CAPTCHA và độ trễ thao tác. Chỉ chọn **một** kiểu nâng cấp Hero hoặc Tháp. Ô Hero được đánh số 1–12; để trống số cấp/đợt để dùng mặc định của phần tự động.
   Checkbox **Replay khi thua > 3 lần liên tiếp** nằm ngay dưới các nút chế độ: bật để chuyển Wave/Skip sang Replay từ **lần thua thứ 4**. Thắng một trận sẽ reset bộ đếm; mỗi trận thua chỉ tính một lần dù thấy HP bằng 0 và bảng **DEFEAT** qua nhiều khung hình. Mặc định tùy chọn này tắt và được lưu riêng cho từng giả lập.
   Trong tab **Kỹ năng Boss**, mỗi **Hero 1–9**, **Town Archer 1/2** và **Smith** có hai checkbox: **Dùng** để bật/tắt skill và **Chỉ Boss** để giữ skill đến màn Boss. Có thể tích nhiều skill Boss cùng lúc. Bỏ **Dùng** sẽ tắt skill cả ở wave thường lẫn Boss; tích **Dùng** và bỏ **Chỉ Boss** để dùng bình thường. Smith vẫn chỉ hồi khi HP dưới 50%. Bật **Dùng Altar skill khi gặp Boss** để bấm Altar một lần khi Boss xuất hiện. Các lựa chọn được lưu riêng cho từng giả lập; cấu hình một skill Boss cũ được nạp vào checkbox tương ứng.
   Nút **Bắt đầu đánh rồng** (cạnh nút **Bắt đầu** của Wave/Replay/Skip) mở Dungeon, chọn con rồng trong tab **Rồng & Dungeon**, đánh, bấm **GET** nhận đồ rồi lặp lại. Tab này có danh sách skill và nút **Altar lên rồng** riêng, không ảnh hưởng tab Kỹ năng Boss. Sau mỗi **N lượt** (thắng hoặc thua đều tính, `0` = không rã) tool mở túi, vào tab **A** và rã đúng **số đồ** đã chọn, bấm SALVAGE hai lần như trong game. Tool chỉ rã món có chữ **A** và nút **EQUIP** (chưa mặc), **kể cả đồ A đã có từ trước**, và **không khôi phục được**. Đồ bậc khác, rương và đồ đang mặc được bỏ qua. CAPTCHA, quảng cáo và **Nâng Hero/Tháp** dùng chung lựa chọn ở tab **Thiết lập thao tác**; đủ kim cương thì tool nâng ở màn hình chính giữa hai lượt rồi đánh tiếp. Nút **Bắt đầu dungeon** đánh **Beginner/Intermediate/Expert Dungeon** theo cùng cách, dùng chung skill và Altar (Altar bấm khi trùm xuất hiện; skill tích **Chỉ Boss** được giữ đến khi trùm xuất hiện, còn rồng luôn tính là Boss): không rớt đồ thì đánh tiếp, có bảng đồ thì bấm **GET**. Ô **Rã cả đồ tím (S)** rã thêm trang bị bậc S chưa mặc sau khi hết đồ bậc A, tính chung vào **Số đồ rã**; mặc định tắt. Dungeon rớt rune nên không chạy phần rã đồ, và mỗi lượt tốn bản đồ trong game. Dòng lệnh dungeon: `--mode dungeon --dungeon intermediate`. Dòng lệnh đánh rồng: `--mode dragon --dragon legendary --salvage-every 10 --salvage-count 10`; `--disabled-skills`, `--boss-skills` và `--boss-altar-skill` khi đó áp dụng cho rồng.
   Khi đang chạy, nút vừa bấm chuyển sang màu đỏ thành **Dừng**; bấm lại để dừng phiên của giả lập đang chọn. Mỗi giả lập chỉ chạy một tác vụ, nên nút còn lại bị khóa đến khi dừng xong. Bảng **Phiên làm việc** đếm **Lượt đánh** và **Đồ đã rã** riêng cho từng phiên đánh rồng, bắt đầu lại từ 0 khi mở phiên mới.
3. **Chạy thử (không bấm)** được bật mặc định cho cấu hình mới. Bấm **Bắt đầu** để quan sát hành động dự kiến. Bỏ chọn Chạy thử để gửi thao tác thật. Thời gian `0` chạy liên tục; nhập số giây dương để tự dừng.
4. Theo dõi bảng **Phiên làm việc** và **Nhật ký hoạt động**. Chọn một hàng rồi bấm **Dừng phiên chọn**, hoặc **Dừng tất cả**. Có thể chọn instance khác và bắt đầu phiên riêng; khi chạy nhiều phiên, cần chọn rõ từng instance. Cấu hình của mỗi instance được lưu riêng trong `desktop_settings.json`, được nhớ khi chuyển instance, bắt đầu hoặc đóng ứng dụng; **Lưu cấu hình / Ctrl+S** lưu ngay.
5. Nút **Mở nhật ký** mở thư mục chứa `logs/desktop-*.log`. Tiến trình nâng Tháp chỉ hiện trên giao diện, không ghi vào tệp nhật ký phiên. Chọn **Chỉ phiên chọn** để lọc nhật ký trên màn hình. Giao diện giữ tối đa 2.500 dòng gần nhất.

**Dừng** yêu cầu tiến trình auto thoát và giải phóng tài nguyên như khi nhấn Ctrl+C. Nếu sau 8 giây tác vụ chưa phản hồi, giao diện kết thúc cây tiến trình của phiên đó. Đóng ứng dụng khi còn phiên chạy sẽ hỏi để dừng các phiên trước khi thoát. Không có chức năng tạm dừng/tiếp tục giữa chừng trong bản này. Các yêu cầu về ADB và độ phân giải giả lập ở mục 1 vẫn áp dụng. Khi dùng `Tự chọn cửa sổ`, cách chọn thiết bị giữ nguyên theo CLI; hãy chọn instance cụ thể khi có nhiều cửa sổ.

## 1. Cài đặt

- **Windows** với Python 3.10 trở lên. Chế độ đọc video dùng Windows Media Foundation.
- **BlueStacks 5** cho chế độ chạy trực tiếp:
  - Trong **Settings → Display**: chọn **Landscape**, độ phân giải **1280 × 720 (16:9)** và **240 DPI** cho từng instance để khớp với ảnh mẫu trong `video2.mp4`.
  - Trong **Settings → Advanced**: bật **Android Debug Bridge (ADB)** cho mọi instance cần chạy auto.
- **NumPy** và **Pillow** được liệt kê trong [requirements.txt](requirements.txt). Giữ [play_templates.npz](play_templates.npz), [tower_templates.npz](tower_templates.npz), [hero_templates.npz](hero_templates.npz) và [ad_close_video_templates.npz](ad_close_video_templates.npz) cùng thư mục với mã nguồn.

Mở PowerShell và chạy các lệnh sau (thay `D:\AutoGC` bằng thư mục dự án của bạn):

```powershell
Set-Location 'D:\AutoGC'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Chạy thử trên video

```powershell
.\.venv\Scripts\python.exe autoplay.py --video video2.mp4
.\.venv\Scripts\python.exe autoplay.py --video video2.mp4 --mode replay
.\.venv\Scripts\python.exe captcha.py video1.mp4
```

- `video2.mp4` có đoạn đánh wave, xem quảng cáo nhận vàng và chơi Replay. Auto play in các hành động dự kiến với tiền tố `PREVIEW`.
- `video1.mp4` có ba lượt CAPTCHA. `captcha.py` in thời gian, vị trí cốc ban đầu, vị trí dự đoán cuối và số khung hình hỗ trợ dự đoán.

## 3. Chạy trên BlueStacks 5

Tool **tự động dò đường dẫn cài đặt BlueStacks 5** (`HD-Adb.exe` và `bluestacks.conf`) qua Windows Registry, tiến trình đang chạy và các ổ đĩa (`C:`, `D:`, `E:`, ...) kể cả khi bạn cài ở ổ đĩa/thư mục tùy chỉnh. Tool cũng **tự động `adb connect`** tới cổng TCP hiện hành (`status.adb_port`) của từng instance.

1. Mở Grow Castle trên BlueStacks 5 và để game ở màn chính có nút **Battle** và **Replay**. Tự đóng các hộp thoại lạ đang che màn hình (như hộp vật phẩm **Staff**).
2. Kiểm tra danh sách các instance BlueStacks 5 mà tool nhận diện được:

```powershell
.\.venv\Scripts\python.exe autoplay.py --list
```

Lệnh `--list` hiển thị đường dẫn `HD-Adb.exe`, `bluestacks.conf`, cùng danh sách từng instance (`--index`, `--instance`, tiêu đề cửa sổ, cổng `127.0.0.1:<port>` và trạng thái cửa sổ).

### Khi chỉ mở 1 cửa sổ BlueStacks 5

Nếu trên máy chỉ đang mở đúng một cửa sổ BlueStacks 5, tool tự chọn cửa sổ đó mà không cần truyền thêm tham số định danh:

```powershell
# Xem trước tool sẽ bấm gì trong 15 giây
.\.venv\Scripts\python.exe autoplay.py --seconds 15

# Bấm thật, bắt đầu bằng wave mới
.\.venv\Scripts\python.exe autoplay.py --tap

# Bấm thật, bắt đầu bằng Replay 100%
.\.venv\Scripts\python.exe autoplay.py --mode replay --tap

# Bấm thật, bật chế độ Skip WAVES (chọn 10, 20 hoặc mặc định 30 khi đủ kim cương trắng tương ứng)
.\.venv\Scripts\python.exe autoplay.py --skip --tap
.\.venv\Scripts\python.exe autoplay.py --skip 20 --tap
.\.venv\Scripts\python.exe autoplay.py --skip 10 --tap
```

### Khi chạy nhiều cửa sổ cùng lúc (Multi-Instance)

Mở một cửa sổ PowerShell riêng cho mỗi giả lập cần chạy và chỉ định giả lập qua `--instance` (khóa nội bộ như `Pie64`, `Pie64_1`, `Rvc64_1` hoặc tên đặt trong Multi-Instance Manager), `--index` hoặc `--serial`:

```powershell
# PowerShell 1 — điều khiển instance đầu tiên
.\.venv\Scripts\python.exe autoplay.py --instance Pie64 --tap --auto-captcha

# PowerShell 2 — điều khiển instance thứ hai chạy song song
.\.venv\Scripts\python.exe autoplay.py --instance Pie64_1 --tap --auto-captcha

# Hoặc chọn theo tên hiển thị của cửa sổ / theo số thứ tự / theo serial ADB:
.\.venv\Scripts\python.exe autoplay.py --instance "BlueStacks App Player 1" --tap
.\.venv\Scripts\python.exe autoplay.py --index 1 --tap
.\.venv\Scripts\python.exe autoplay.py --serial 127.0.0.1:5565 --tap
```

Nếu bạn dùng bản BlueStacks 5 di động không ghi Registry, có thể chỉ định trực tiếp đường dẫn bằng `--adb "D:\BlueStacks_nxt\HD-Adb.exe"` và `--conf "D:\BlueStacks_nxt\bluestacks.conf"`.

Chỉ `--tap` mới gửi thao tác bấm. Mỗi instance có khóa phiên riêng (`.autoplay-*.lock`) để tránh chạy trùng, kể cả khi BlueStacks đổi cổng ADB động sau lần khởi động lại. Chỉ tính năng nâng Hero lưu trạng thái theo instance (`.hero-slot-upgrade-*.json` hoặc `.hero-upgrade-*.json`). Trước mỗi cú bấm, tool xác nhận Grow Castle đang là ứng dụng hiển thị trên thiết bị đó. Dùng `Ctrl+C` để dừng hoặc thêm `--seconds 60` để giới hạn thời gian chạy.

## 4. Auto play hoạt động thế nào

| Tình huống | Hành động |
| --- | --- |
| Màn chính | Tool nhận diện các nút từ ảnh mẫu và bấm **Battle** hoặc **Replay** theo chế độ đang chạy. Trong menu Replay, tool chọn ô **100%**. |
| Đang đánh | Nhận diện HUD, nút tốc độ **2x hoặc 3x** (mẫu riêng cho từng biểu tượng) và **WAVE** hoặc **BOSS**, cho phép các dấu giao diện cùng lệch dọc tối đa 3 pixel trên khung 1280 × 720; theo dõi 2 kỹ năng Archer và 9 ô Hero. Sau khi bấm một ô, chỉ bấm lại ô đó khi thanh được thấy không đầy trong 2 khung hình liên tiếp. |
| Rương **Mimic** | Ở mọi chế độ auto (`wave`, `replay`, màn thường, màn Boss hay màn chính), khi thấy rương **Mimic** mở miệng có bàn tay chỉ vào trên sân, tool ưu tiên bấm trực tiếp vào rương để nhận thưởng ngay. |
| Hộp **Wave Skip** | Mặc định bấm **X** để đóng hộp và tiếp tục đánh. Khi bật `--skip [10\|20\|30]` (mặc định `30` nếu không truyền số, hoặc `--mode skip` / `skip10` / `skip20` / `skip30`), tool ưu tiên nhận diện mốc đã chọn và bấm ngay khi xác nhận đủ **kim cương trắng** và đúng nút **10 / 20 / 30 WAVES**; nếu xác nhận chưa đủ thì bấm **X**. Nếu chưa đọc được kim cương hoặc chưa nhận diện được nút, tool ghi lý do và tiếp tục quan sát; hộp có thể tự hết giờ trước khi nhận diện được. |
| **Victory** | Tool chờ về màn chính, ưu tiên hộp thưởng vàng nếu đã bật tự xem quảng cáo, rồi tiếp tục theo chế độ hiện tại. |
| HP lâu đài về **0** hoặc bảng **DEFEAT** | Khi bật **Replay khi thua > 3 lần liên tiếp**, tool đếm mỗi trận thua một lần và chuyển Wave/Skip sang Replay ở lần thua thứ 4. Thắng sẽ reset bộ đếm; khi bỏ checkbox, tool tiếp tục chế độ Wave/Skip đã chọn. |
| **CAPTCHA** | Tool tạm dừng đánh. Nếu bật `--auto-captcha`, tool thử chọn một lần. Khi cần giải tay, auto play chờ bạn xử lý rồi tiếp tục. |
| Màn hình chưa nhận diện | Tool chờ. Nếu đang có hộp thoại lạ, hãy tự xử lý để game quay lại màn đã biết. |

Tool lấy ảnh qua ADB, chuẩn hóa ảnh về 1280 × 720 để đối chiếu mẫu, rồi quy đổi tọa độ bấm theo kích thước ảnh thật.

### Nâng Hero và chừa lại 1 kim cương trắng

Dùng `--upgrade-hero hero-1` đến `--upgrade-hero hero-9` để chọn một trong 9 ô Hero theo thứ tự trái sang phải, trên xuống dưới của các ô kỹ năng trong trận. `hero-5` là ô giữa. Đợt nâng bắt đầu từ **2 kim cương trắng** theo mặc định. Dùng `--hero-min-gems` để đặt ngưỡng khác.

```powershell
.\.venv\Scripts\python.exe autoplay.py --tap --upgrade-hero hero-5
.\.venv\Scripts\python.exe autoplay.py --mode replay --tap --upgrade-hero hero-5 --hero-min-gems 20
```

Tool ưu tiên **LV UP +10** khi đọc được nút và giá, và số dư sau khi trả vẫn còn ít nhất 1 kim cương trắng. Tool kiểm tra đúng Hero, cấp và giá trên khung hình mới trước khi bấm và chỉ nâng tiếp sau khi xác nhận cấp tăng và số dư giảm đúng. Ví dụ, với số dư `16+78` và giá 1 kim cương mỗi cấp, tool nâng tối đa 15 cấp. Lần nâng chưa xác nhận được lưu trong nhật ký riêng của instance để kiểm tra khi chạy lại.

### Nâng Hero hoặc Tháp theo số cấp

Tính năng mặc định tắt. Dùng `--upgrade-hero [SỐ_KC]` để nâng Hero tại ô chọn bằng `--hero-slot 1..12`, hoặc `--upgrade-tower [SỐ_KC]` để nâng tầng tháp thứ hai từ dưới lên, kết hợp cùng bất kỳ chế độ đánh nào (`wave`, `skip`, `replay`). Nếu không truyền số theo sau `--upgrade-hero` / `--upgrade-tower` thì mặc định kích hoạt ở mốc **50 kim cương trắng**. Nếu không chọn ô, Hero mặc định là **ô 3** (góc trên bên phải), tương thích lệnh cũ.

Các ô Hero được đánh số **trái sang phải, trên xuống dưới**:

```text
 1   2   3
 4   5   6
 7   8   9
10  11  12
```

Chọn ô có Hero đã gắn. Sau khi kết thúc trận ở chế độ Wave (kể cả Skip), tool chờ màn chính ổn định thêm **4 giây** trước khi nâng Hero hoặc bắt đầu trận tiếp, để thông báo xếp hạng có thời gian biến mất. Chế độ Replay giữ nguyên thời gian như trước. Nếu đang khôi phục một đợt nâng chưa kết thúc sau khi dừng chương trình, hãy chạy lại với ô cũ để xử lý xong đợt đó trước khi đổi ô.

```powershell
# Chạy Wave và tự nâng Hero góc trên bên phải khi kim cương trắng >= 50 (mặc định)
.\.venv\Scripts\python.exe autoplay.py --tap --upgrade-hero

# Chọn Hero ô 1 hoặc ô 12, đồng thời chọn mốc 30 hoặc 80 kim cương trắng
.\.venv\Scripts\python.exe autoplay.py --mode replay --tap --upgrade-hero 30 --hero-slot 1
.\.venv\Scripts\python.exe autoplay.py --instance Pie64_1 --mode replay --tap --upgrade-hero 80 --hero-slot 12

# Tự nâng Tháp (tầng 2 từ dưới lên) ở mốc mặc định 50 hoặc tự chọn mốc 30 / 60 kim cương trắng
.\.venv\Scripts\python.exe autoplay.py --tap --upgrade-tower
.\.venv\Scripts\python.exe autoplay.py --mode replay --tap --upgrade-tower 30
.\.venv\Scripts\python.exe autoplay.py --tap --upgrade-tower 60
```

1. Khi thấy số **kim cương trắng đạt mốc đã chọn** (mặc định `50`, tự bỏ qua phần kim cương cộng thêm màu cam như `+500`):
   - Với `--upgrade-hero`: tool bấm ô Hero đã chọn bằng `--hero-slot` (mặc định ô 3, `(461, 92)`) để mở bảng thông tin của Hero đang gắn tại ô đó.
   - Với `--upgrade-tower`: tool bấm ô chuyển tầng tháp `(380, 457)` rồi mở ô tầng tháp thứ hai từ dưới lên `(380, 366)` (nhận diện mọi loại tháp lâu đài đang gắn tại ô đó như Lightning, Minigun, Ballista, Cannon, Shield, Gold...).
2. Tool đọc cấp hiện tại và giá kim cương trên nút **LV UP** (`💎 1`, `2` hoặc `3` kim cương) tại `(896, 470)`. Sau khi nâng 10 cấp và thanh **`LV UP +10`** bật lên ở phía dưới, nếu số kim cương trắng còn lại đủ cho nút **LV UP +10** (`💎 10`, `20`...) và số cấp cần nâng còn từ `10` trở lên thì tool tự động bấm **LV UP +10** `(405, 628)` để tiết kiệm thời gian; khi kim cương trắng còn ít hơn giá `+10` thì tự quay về bấm **LV UP** đơn cho đến hết kim cương trắng.
3. Sau mỗi lần bấm (`+1` hoặc `+10`), tool xác nhận cấp tăng đúng tương ứng và số kim cương trắng giảm đúng giá vừa đọc. Đợt nâng kết thúc khi đủ số cấp mục tiêu (`max(50, mốc kim cương)`, hoặc tùy chỉnh bằng `--upgrade-levels`), hoặc dừng sớm ngay khi số kim cương trắng còn lại nhỏ hơn giá nâng tiếp theo để **không bao giờ trừ lẹm vào phần kim cương cam (`+500`)**.
4. Tool bấm nút **X** `(994, 160)` để đóng bảng thông tin Hero/Tháp, bấm tiếp nút **X** `(1247, 76)` để đóng danh sách Hero/Tháp bên phải (khôi phục lại giao diện ô Hero nếu vừa nâng Tháp), rồi tiếp tục đánh theo chế độ đang chọn. Nếu có cú bấm bị hụt nhịp hoặc gặp bất kỳ lỗi đọc số liệu nào giữa chừng, tool tự động thử bấm lại hoặc đóng toàn bộ bảng nâng cấp để thoát ra màn chính và tiếp tục đi wave theo chế độ đã chọn (không bị kẹt lại trong bảng nâng cấp).

Tool chỉ giữ trạng thái nâng Tháp trong bộ nhớ của phiên đang chạy. Khi chạy lại, tool đọc cấp và kim cương trên màn hình, bỏ qua các tệp `.tower-upgrade-*` cũ và không tạo bản sao lịch sử.

Khi bật nâng Tháp, tool đọc số kim cương trắng trong lúc chờ quảng cáo sau trận thắng. Sau khi xử lý quảng cáo, nếu số dư hoặc vị trí ô tháp chưa rõ, tool chờ tối đa 2,5 giây để kiểm tra trước khi vào Wave hoặc Replay. Nếu vẫn chưa đọc được, tool hiện `Tower Home reading not verified`, tiếp tục đánh và kiểm tra lại sau trận tiếp theo.

Nếu cấp và số dư chưa đổi sau khi bấm nâng, tool chờ thêm ít nhất 0,85 giây kể từ lần đầu thấy cả hai số vẫn giữ nguyên. Tool chỉ thử lại khi xác nhận đúng mức nâng và giá cũ, tối đa 3 lần. Nếu game cập nhật chậm trong lúc kiểm tra lại, tool vẫn đối chiếu với lần bấm trước.

Khi dừng phiên và đổi sang ô Hero khác lúc đợt nâng cũ chưa xong, tool lưu bản sao nhật ký cũ dưới tên `*.previous-<id>.json`, đóng bảng Hero cũ rồi về màn chính trước khi mở ô mới. Đợt nâng mới đọc lại cấp, giá và số dư kim cương; lệnh nâng chưa xác nhận của ô cũ được giữ trong bản sao. Cơ chế này áp dụng cho cả `--hero-slot` và `--upgrade-hero hero-N`. Khi bắt đầu nâng Hero mà có sẵn một bảng chi tiết chưa xác định được ô, tool cũng đóng bảng đó để chọn lại từ màn chính.

### Quảng cáo thưởng vàng

Tool mặc định tự xem quảng cáo thưởng vàng. Dùng `--ads` để bật hoặc `--no-ads` để bỏ qua **GET** và tiếp tục chơi. Cả hai tùy chọn dùng được với Wave, Skip, Replay, `--auto-captcha`, `--upgrade-hero` và `--upgrade-tower`.

```powershell
# Chạy Wave và tự xem quảng cáo
.\.venv\Scripts\python.exe autoplay.py --mode wave --tap --ads

# Chạy Wave và bỏ qua quảng cáo
.\.venv\Scripts\python.exe autoplay.py --mode wave --tap --no-ads
```

1. Sau khi thắng, tool chờ hộp thưởng xuất hiện trước khi đánh tiếp, nhận diện biểu tượng vàng cùng nút **GET** (có hoặc không có dòng đếm ngược) rồi bấm một lần.
2. Khi cửa sổ quảng cáo đang hiển thị (AdMob, UnityAds, AppLovin, IronSource, Vungle, Mintegral...), tool tạm dừng vào trận, dùng kỹ năng, giải CAPTCHA và nâng tháp.
3. Khi quảng cáo phát xong, tool kết hợp 4 lớp để đóng quảng cáo trên cả **màn hình ngang (`16:9`) lẫn quảng cáo xoay dọc (`9:16`)**, hỗ trợ cả **Tiếng Việt lẫn Tiếng Anh**:
   - Đối chiếu các mẫu ảnh kết thúc (**Reward granted**, **Learn More**, **Watch now**). Với hộp **Close Video?** trên màn hình ngang, tool nhận diện nút trực tiếp từ ảnh. Tool chọn **CLOSE VIDEO** khi thấy **Reward granted**, và chọn **RESUME VIDEO** khi chưa xác nhận được thưởng.
   - Đọc trực tiếp cây giao diện Android (`uiautomator dump`) để lấy tọa độ thật của nút **Đóng / Close / Bỏ qua / Skip / `>>` / `✕`** hoặc nút cạnh nhãn *Đã trao phần thưởng* (tự chờ nếu còn bộ đếm ngược, và tự bấm **Tiếp tục xem / Resume** nếu hiện hộp thoại cảnh báo mất thưởng).
   - Dò hình học biểu tượng nút **`X`** ở góc trên màn hình cho các quảng cáo WebGL/Canvas không xuất cây UI.
   - Tự gửi phím **BACK** của Android nếu quảng cáo tự bật bảng Google Play đè lên hoặc bị kẹt ở màn kết thúc sau khi đã hết giờ.
4. Game tự cộng vàng khi quay lại màn chính (`gold HUD changed`).

### Tự giải CAPTCHA cốc kim cương

Tính năng **mặc định bật sẵn** mỗi khi chạy kèm `--tap` (có thể truyền rõ `--auto-captcha` hoặc tắt bằng `--no-auto-captcha`).

```powershell
# Tự đánh + tự nâng Hero + tự giải CAPTCHA (mặc định bật sẵn khi có --tap)
.\.venv\Scripts\python.exe autoplay.py --serial 127.0.0.1:5555 --mode replay --tap --upgrade-hero 30

# Nếu muốn tắt tự giải CAPTCHA để tự chọn bằng tay
.\.venv\Scripts\python.exe autoplay.py --mode wave --tap --no-auto-captcha
```

Tool hỗ trợ 3 tầng thu hình CAPTCHA theo thứ tự ưu tiên để đạt độ chính xác cao nhất:
1. **Quay trực tiếp 60 FPS bên trong Android qua `adb shell screenrecord` (ưu tiên mặc định)**: lấy trọn vẹn chuyển động ~60 FPS mượt mà, **hoàn toàn không dính các nút phím ảo (`B`, `N`, `M`) của BlueStacks**, không bị đen hình trên OpenGL/Vulkan và giải được ngay cả khi cửa sổ giả lập đang bị cửa sổ khác che khuất hoặc chạy nhiều instance cùng lúc.
2. **Luồng `adb exec-out screencap` thô tốc độ cao** nếu bản Android của giả lập không hỗ trợ `screenrecord`.
3. **Chụp khung game 16:9 của cửa sổ giả lập trên Windows** làm phương án dự phòng cuối.

Nếu bộ dò trả về `no selection` vì bất kỳ lý do nào, tool chạm **cốc trên cùng (top)** rồi chờ **10 giây** trước lần thử tiếp theo. Các lỗi khác (hoặc khi hiện lại nút **START**) thì thử lại sau 3 giây. Tool tiếp tục thử không giới hạn số lần cho đến khi CAPTCHA được giải hoặc phiên chạy kết thúc; số lần thử trong log tăng dần trong suốt lượt CAPTCHA. Tối đa 10 bản ghi `.mp4` chưa chọn gần nhất được giữ trong `logs` để kiểm tra lại bằng `captcha.py`.

### Kỹ năng hồi máu khẩn cấp Smith & cơ chế giả lập thao tác người thật (`--humanize`)

- **Tự cast Smith khi máu lâu đài `< 50%`**: Tool theo dõi thanh hồi chiêu của ô Hero **hàng trên cùng ở giữa** `(373, 92)` và mức máu tại mốc `50%` của thanh **Castle HP**. Khi máu `>= 50%` tool giữ nguyên không bấm phí; ngay khi máu tụt `< 50%` sẽ ưu tiên bấm Smith trước tiên.
- **Cast skill nhanh**. Tool ưu tiên **Smith (`HP < 50%`) → Hero 1..9 → Town Archer 1 → Town Archer 2**. Các Hero được quét từ trái sang phải, trên xuống dưới; Town Archer chỉ được kích khi không còn Hero sẵn sàng và được phép dùng. Mỗi ô được bấm lại sau 2 khung hình trận liên tiếp cho thấy thanh chưa đầy, hoặc khi sang trận mới. Trận cần ổn định ít nhất **`0.45s`**. Tool chụp khung hình kế tiếp song song với lệnh cast trước đó. Khoảng cách tối thiểu giữa hai lệnh là **`0.15s`**. Dòng log `TAP cast ...` ghi thời điểm gửi lệnh, nên khoảng cách thực tế còn phụ thuộc vào tốc độ ADB và giả lập. Tool bỏ qua ảnh lệch tỉ lệ 16:9 quá 3% và tạm dừng cast khi quảng cáo, CAPTCHA hoặc menu đang mở.
- **Chụp ảnh trên LDPlayer**. Mặc định dùng ảnh ADB rời, cách nhau ít nhất **`0.30s`** để giảm tải giả lập. Thêm `--battle-stream` để bật luồng ảnh RGB liên tục trong trận. BlueStacks bật luồng này theo mặc định. Dùng `--no-battle-stream` để chọn ảnh ADB rời.
- **Chọn skill sử dụng**. Bỏ checkbox **Dùng** ở tab **Kỹ năng Boss** để tắt một skill. CLI tương ứng: `--disabled-skills hero-3 archer-2 smith`; những skill này không được kích cả khi gặp Boss. Mặc định các Hero, Town Archer và Smith đều được bật.
- **Chừa nhiều skill cho Boss**. Tích các checkbox **Chỉ Boss** hoặc dùng `--boss-skills hero-1 hero-5 archer-2` để giữ nhiều kỹ năng đến khi xuất hiện thanh **BOSS**. Có thể chọn `smith`, `hero-1` đến `hero-9`, `archer-1`, `archer-2`. Các Hero được giữ sẽ ưu tiên trong nhóm Hero tại màn Boss; Town Archer vẫn dùng sau Hero. Cờ cũ `--boss-skill hero-5` vẫn dùng được.
- **Altar skill cho Boss**. Bật `--boss-altar-skill` để bấm thêm Altar skill tại góc trái `(118, 180)` một lần khi xuất hiện thanh **BOSS**. Tắt rõ ràng bằng `--no-boss-altar-skill`; mặc định tính năng này tắt.
- **Mặc định bật `--humanize` khi chạy `--tap`** (có thể tắt bằng `--no-humanize`):
  - Smith, Archer và Hero dùng chung một kết nối ADB để bấm đúng tâm ô sau khi kiểm tra game đang ở foreground. Trong chế độ xem trước, log có dạng `PREVIEW cast skill 1 (293, 184)`.
  - Chọn mốc hoặc đóng **Wave Skip** đều bấm ngay khi nhận diện được hộp và xác định hành động, bỏ thời gian chờ menu; giữ chạm nhanh **`35–60ms`** kèm lệch tọa độ. Các nút ngoài trận khác, quảng cáo và CAPTCHA dùng chạm tự nhiên (`46–162ms`) với độ trượt vi mô (`0–2px`). Tool thay đổi nhịp thao tác ngoài trận và tự nghỉ ngắn vài giây ở màn chính sau mỗi `18–32` trận.
  - Đặt tên file quay tạm trung lập trong Android (`/data/local/tmp/scr_*.mp4`) và tự xóa sạch sau mỗi lượt CAPTCHA.

### Bộ dò CAPTCHA độc lập

```powershell
# Liệt kê các cửa sổ BlueStacks 5
.\.venv\Scripts\python.exe bluestacks_captcha.py --list

# Quan sát CAPTCHA trực tiếp từ một cửa sổ BlueStacks 5
.\.venv\Scripts\python.exe bluestacks_captcha.py --instance Pie64

# Thử bấm đúng một lần rồi thoát, sau khi xác minh bàn cốc qua ADB
.\.venv\Scripts\python.exe bluestacks_captcha.py --instance Pie64 --tap
```

## 5. Chạy trên LDPlayer 9

Nếu vẫn muốn chạy trên LDPlayer 9, thêm `--emulator ldplayer` hoặc truyền đường dẫn `--ldconsole` như trước:

```powershell
.\.venv\Scripts\python.exe autoplay.py --emulator ldplayer --index 0 --tap
.\.venv\Scripts\python.exe autoplay.py --ldconsole "D:\LDPlayer\LDPlayer9\ldconsole.exe" --index 0 --tap
.\.venv\Scripts\python.exe ldplayer_captcha.py --index 0 --tap
```

Để chạy hai LDPlayer cùng lúc, bật **ADB local connection** riêng trong cài đặt của **từng instance**, rồi khởi động lại instance vừa đổi. Trong giao diện tool, chọn instance **0** và bấm **Bắt đầu**, sau đó chọn instance **1** và bấm **Bắt đầu** lần nữa; mỗi phiên có cấu hình, khóa và nhật ký riêng. Chỉ số `0` tương ứng `emulator-5554` / `127.0.0.1:5555`, chỉ số `1` tương ứng `emulator-5556` / `127.0.0.1:5557`. Tool tự thử cổng ADB cục bộ đúng instance nếu serial `emulator-*` chưa được ADB nhận diện, và báo rõ instance nào đang tắt ADB.

Khi chạy autoplay với **LDPlayer và `--tap`** (kể cả từ giao diện Windows), tool tự khởi động lại đúng instance nếu lệnh ADB bị timeout/lỗi hoặc thiết bị mất kết nối. Nếu quảng cáo chưa trở lại game sau **100 giây**, tool cũng khởi động lại instance đó. Tool chờ Android khởi động xong, mở lại **Grow Castle**, rồi tiếp tục chế độ đã chọn. Nếu LDPlayer bị treo không chịu đóng, tool kết thúc các tiến trình của đúng instance đó trước khi mở lại. Nhật ký có dòng `LDPlayer recovery` để theo dõi tiến trình phục hồi. Thời gian phục hồi vẫn tính vào `--seconds`; có thể dừng bằng Ctrl+C hoặc nút Dừng trong giao diện.

Nếu ảnh PNG do ADB trả về bị thiếu dữ liệu (`image file is truncated`) hoặc không giải mã được, tool bỏ ảnh lỗi và chụp lại ngay. Một ảnh hợp lệ sẽ đặt lại bộ đếm của phiên. Khi gặp **5 ảnh lỗi liên tiếp**, phiên LDPlayer đang chạy thao tác thật sẽ khởi động lại đúng instance, mở Grow Castle và tiếp tục chạy. Chế độ chạy thử không khởi động lại giả lập.

## 6. Tổng hợp nhanh các cờ dòng lệnh (`autoplay.py`)

| Nhóm | Cờ | Mặc định | Tác dụng ngắn gọn |
| --- | --- | --- | --- |
| **Chế độ chạy** | `--tap` | Tắt (`PREVIEW`) | Gửi thao tác bấm thật vào giả lập. |
| | `--mode {wave,replay,skip,skip10,skip20,skip30}` | `wave` | Chọn chế độ: đi `wave` mới, đánh lại `replay` 100%, hoặc đi wave kèm `skip` (`30` / `10` / `20`). |
| | `--auto-replay-on-loss` / `--no-auto-replay-on-loss` | Tắt | Chuyển Wave/Skip sang Replay sau hơn 3 trận thua liên tiếp (từ lần thứ 4). |
| | `--skip [{10,20,30}]` | Tắt (`30` nếu bật không số) | Chọn mốc **10**, **20** hoặc **30 WAVES** ở hộp Wave Skip khi kim cương trắng `>=` mốc đã chọn. |
| | `--seconds N` | `0` (vô hạn) | Giới hạn thời gian chạy `N` giây rồi tự dừng. |
| | `--battle-stream` / `--no-battle-stream` | BlueStacks bật, LDPlayer tắt | Bật hoặc tắt luồng ảnh RGB liên tục trong trận. |
| | `--video FILE` | — | Chạy thử/xem trước quyết định trên file video `.mp4`. |
| **Tự động & chống bot** | `--ads` / `--no-ads` | `--ads` | Bật / tắt tự mở và đóng quảng cáo thưởng vàng **GET**. |
| | `--auto-captcha` / `--no-auto-captcha` | `--auto-captcha` | Bật / tắt tự giải CAPTCHA cốc kim cương khi chạy `--tap`. |
| | `--humanize` / `--no-humanize` | `--humanize` | Bật / tắt lệch tọa độ chạm tự nhiên, biến thiên thời gian ngoài trận & nghỉ ngắn chống phát hiện bot. |
| | `--boss-skill SLOT` | Tắt | Chừa một skill đến khi xuất hiện thanh Boss (cờ cũ), ví dụ `--boss-skill hero-5`. |
| | `--boss-skills SLOT [SLOT ...]` | Tắt | Chừa nhiều skill cho Boss, ví dụ `--boss-skills hero-1 hero-5 archer-2`. |
| | `--disabled-skills SLOT [SLOT ...]` | Không tắt skill nào | Tắt các skill đã chọn ở mọi màn, ví dụ `--disabled-skills hero-3 smith`. |
| | `--boss-altar-skill` / `--no-boss-altar-skill` | Tắt | Bấm Altar skill tại `(118, 180)` một lần khi xuất hiện thanh Boss. |
| **Nâng cấp kim cương** | `--upgrade-hero [GEMS]` | Tắt (`50` nếu bật) | Tự nâng Hero ở ô đã chọn khi kim cương trắng `>= GEMS` (hỗ trợ nút `+10`). |
| | `--upgrade-hero hero-N` | Tắt | Chọn ô `hero-1` đến `hero-9`, tự nâng và chừa lại ít nhất 1 kim cương trắng. |
| | `--hero-min-gems GEMS` | `2` | Đặt ngưỡng bắt đầu với `--upgrade-hero hero-N`. |
| | `--hero-slot {1..12}` | `3` | Chọn ô Hero khi dùng `--upgrade-hero [GEMS]`. Đánh số từ trái sang phải, trên xuống dưới. |
| | `--upgrade-tower [GEMS]` | Tắt (`50` nếu bật) | Tự nâng Tháp tầng 2 lâu đài `(380, 366)` khi kim cương trắng `>= GEMS` (hỗ trợ nút `+10`). |
| | `--upgrade-gems GEMS` | — | Ghi đè mốc kim cương trắng kích hoạt cho `--upgrade-hero` / `--upgrade-tower`. |
| | `--upgrade-levels LEVELS` | `max(50, GEMS)` | Số cấp nâng tối đa trong mỗi đợt nâng cấp. |
| **Chọn giả lập** | `--list` | — | Liệt kê danh sách các instance giả lập nhận diện được rồi thoát. |
| | `--instance TÊN` | Tự chọn nếu 1 cửa sổ | Chọn cửa sổ BlueStacks 5 theo mã (`Pie64`, `Pie64_1`) hoặc tên tiêu đề cửa sổ. |
| | `--index N` | — | Chọn instance giả lập theo số thứ tự (`0`, `1`, `2`, ...). |
| | `--serial SERIAL` | Tự dò | Chỉ định trực tiếp địa chỉ ADB (`127.0.0.1:5555`, `emulator-5554`, ...). |
| | `--emulator {bluestacks,ldplayer}` | `bluestacks` | Chọn loại giả lập mục tiêu. |
| | `--adb PATH` | Tự dò | Đường dẫn tới `HD-Adb.exe` hoặc `adb.exe`. |
| | `--conf PATH` | Tự dò | Đường dẫn tới `bluestacks.conf`. |
| | `--ldconsole PATH` | — | Đường dẫn tới `ldconsole.exe` (dành cho LDPlayer 9). |

**Ví dụ kết hợp thường dùng:**

```powershell
# Đi wave + Skip 20 + không xem quảng cáo + tự nâng Hero khi đủ 60 kim cương trắng
.\.venv\Scripts\python.exe autoplay.py --tap --skip 20 --no-ads --upgrade-hero 60

# Đi wave + Skip 30 (mặc định khi dùng --skip không kèm số) + xem quảng cáo
.\.venv\Scripts\python.exe autoplay.py --tap --skip

# Treo Replay trên cửa sổ Pie64_1 + xem quảng cáo + tự nâng Tháp khi đủ 50 kim cương trắng
.\.venv\Scripts\python.exe autoplay.py --instance Pie64_1 --mode replay --tap --upgrade-tower 50
```
