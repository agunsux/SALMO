import type { McpPricingCopy } from './mcpPricingPost';

export const asianMcpPricingCopy = {
  vi: {
    seoTitle: 'API Hợp Nhất Polymarket-Kalshi & MCP Đã Giải Quyết Thực Thi, Chưa Giải Quyết Định Giá | SALMO Research',
    title: 'API hợp nhất Polymarket–Kalshi và MCP Skill đã giải quyết khâu thực thi. Chúng chưa giải quyết khâu định giá.',
    description:
      'API thị trường dự đoán hợp nhất giúp đơn giản hóa việc định tuyến lệnh, nhưng bot vẫn mất lợi thế nếu thiếu xác suất hiệu chỉnh theo giải đấu và chuẩn CLV tách bạch.',
    excerpt:
      'Cuối năm 2026, kết nối Polymarket và Kalshi qua MCP chỉ mất vài phút. Không có xác suất bóng đá hiệu chỉnh và benchmark đóng cửa tách riêng, thực thi nhanh chỉ làm tăng tốc độ lỗ trước đường giá đóng cửa.',
    readTime: '6 phút đọc',
    s1: [
      '1. Lớp còn thiếu: Đường ống thực thi so với định giá chuẩn xác',
      'Cuối năm 2026, các API thị trường dự đoán hợp nhất và MCP Agent Skill đã cắt giảm mạnh công sức tích hợp Polymarket và Kalshi. Đọc sổ lệnh, xác thực và gọi công cụ cho AI agent nay chỉ mất vài phút.',
      'Tuy nhiên, hạ tầng thực thi chỉ giải quyết tốc độ gửi lệnh chứ không xác định giá có đang sai lệch hay không. Tự động hóa dựa trên xác suất thiếu hiệu chỉnh không tạo ra lợi thế mà chỉ đẩy nhanh sự chọn lọc bất lợi trước giá đóng cửa sắc bén.',
      'Hai lỗi phổ biến ở bot mã nguồn mở: coi giá giữa bán lẻ là xác suất hợp lý (bỏ qua biên lợi nhuận và độ lệch cửa dưới), và ghép thẳng LLM thô hoặc Poisson chung chung mà không hiệu chỉnh theo từng giải đấu hay theo dõi CLV ngoài mẫu.',
    ],
    s2: [
      '2. Kiến trúc hạ tầng xác suất được hiệu chỉnh (SALMO)',
      'SALMO giới hạn phạm vi ở 8 giải bóng đá châu Âu công khai đang hoạt động: 6 giải Core GO (E0 Premier League, E1 Championship, I1 Serie A, I2 Serie B, D1 Bundesliga, T1 Süper Lig) và 2 giải Pilot (E2 EFL League One, E3 EFL League Two).',
      'Tín hiệu công khai chỉ tập trung vào Moneyline (1X2) và Asian Handicap có kiểm duyệt. Over/Under 2.5 và BTTS đã được gỡ bỏ minh bạch khỏi luồng công khai sau khi ghi nhận CLV thực tế âm.',
      'Hai chuẩn so sánh đóng cửa được tách bạch hoàn toàn (không trộn): Pinnacle chính và Betfair Exchange phụ (giá back gộp trước phí, de-vig Shin 3-way). Mọi bản ghi đều được niêm phong SHA-256 trước giờ bóng lăn.',
    ],
    s3: [
      '3. Ảnh chụp tiến cứu trực tiếp (Cổng xác thực trước doanh thu)',
      'Dữ liệu lấy chỉ đọc từ GET https://salmo.dev/api/public/proof ngày 26/12/2026 (17:23 UTC / 27/12 00:23 WIB), tách biệt hoàn toàn với backtest walk-forward.',
      'SALMO giữ trạng thái chưa thu phí cho tới khi đạt 150–200 mẫu đã chốt; paywall và /api/v1/signals (HTTP 503) vẫn khóa. Cảnh báo phương sai: ROI +18,15% trên n=74 (tỷ lệ trung bình 2,9014) còn nhiễu và dự kiến hồi quy về +4–8%. Chỉ số trọng tâm là CLV trung bình trên +3,4% và tỷ lệ vượt đóng cửa ~68%+.',
    ],
    s4: [
      '4. Kết nối bằng chứng chỉ đọc vào MCP Agent (0 $, không cần auth)',
      'Lập trình viên xây dựng bot Polymarket/Kalshi có thể kiểm tra cấu trúc JSON và dấu SHA-256 mà không cần khóa API hay gói dữ liệu trả phí.',
      'Trỏ MCP client tới https://salmo.dev/api/mcp và xem manifest tại https://salmo.dev/.well-known/mcp.json cùng https://salmo.dev/llms.txt. Có 4 công cụ chỉ đọc: get_salmo_live_proof, get_salmo_sample_signals, get_salmo_league_catalog và get_salmo_b2b_overview.',
    ],
    tableMeta: [
      'Ảnh chụp Sổ Tiến Cứu Trực Tiếp — 2026-12-26T17:23:14Z (1,00 U cố định, chuẩn tách riêng)',
      'Chỉ số',
      'Giá trị trực tiếp',
      'Ghi chú giao thức',
      'Đã chốt / Chờ niêm phong',
      'Mục tiêu cổng xác thực: 150–200 mẫu',
      'Thống kê kết quả',
      'Tỷ lệ thắng 39,86% · Odds TB 2,9014 · 0 hủy',
      'Đơn vị ròng · ROI cố định',
      'Mẫu nhỏ (n=74); dự kiến hồi quy về +4–8%',
      'CLV chính Pinnacle',
      'TB / Trung vị · Vượt đóng cửa · 29/74 khớp',
      'CLV phụ Betfair Exchange',
      'Back gộp trước phí (Shin 3-way) · 44/74 khớp',
      'Tổng độ phủ CLV sắc bén',
      'Hai chuỗi riêng biệt không trộn (blended: false)',
      'Niêm phong chuỗi mới nhất',
      'CONFIRMED_PRE_KICKOFF · 6 mẫu · Telegram msg #11',
    ],
    codeLabel: 'Điểm cuối bằng chứng & Remote MCP chỉ đọc (không cần auth)',
    callout: [
      'Minh bạch ở endpoint mẫu',
      'https://salmo.dev/api/v1/signals/sample trả về cả kết quả thắng lẫn thua (1 WIN và 2 LOSS) để kiểm thử tích hợp thực tế.',
    ],
    faq: [
      '5. Câu hỏi thường gặp',
      [
        'Vì sao API hợp nhất Polymarket–Kalshi và MCP skill vẫn cần mô hình xác suất hiệu chỉnh?',
        'Chúng đơn giản hóa việc định tuyến và xác thực nhưng không tạo lợi thế thống kê. Thiếu hiệu chỉnh theo giải và đo CLV, tự động hóa chỉ đẩy nhanh thua lỗ.',
      ],
      [
        'Vì sao SALMO tách riêng CLV của Pinnacle và Betfair Exchange?',
        'Giá đóng cửa Pinnacle và giá back gộp trên Betfair Exchange có quy ước và thanh khoản khác nhau. Tách riêng giữ tính trung thực kiểm toán.',
      ],
      [
        'Làm thế nào để AI agent kiểm tra SALMO qua Remote MCP miễn phí?',
        'Kết nối tới https://salmo.dev/api/mcp hoặc đọc https://salmo.dev/llms.txt và https://salmo.dev/.well-known/mcp.json. Cả 4 công cụ chỉ đọc đều miễn phí và không cần khóa.',
      ],
    ],
    links: [
      'Mở Sổ Công Khai Đã Xác Minh',
      'Xem API JSON B2B',
      'Xem tín hiệu đang hoạt động',
      'Đọc: +EV bóng đá so với S&P 500 & ExPrysm',
    ],
    sourcesHeading: 'Điểm cuối công khai & manifest xác minh',
    disclaimer:
      'Chỉ phục vụ nghiên cứu hiệu quả thị trường và thông tin (18+). SALMO không phải nhà cái hay đơn vị tư vấn đầu tư. Dữ liệu đang xác thực không bảo đảm kết quả tương lai.',
  },
  th: {
    seoTitle: 'API รวม Polymarket-Kalshi และ MCP แก้ปัญหาการส่งคำสั่งได้ แต่ยังไม่ได้แก้เรื่องราคายุติธรรม | SALMO Research',
    title: 'API รวม Polymarket–Kalshi และ MCP Skills แก้ปัญหาการส่งคำสั่ง แต่ยังไม่ได้แก้ปัญหาการประเมินราคา',
    description:
      'API ตลาดคาดการณ์แบบรวมช่วยเชื่อมแพลตฟอร์มได้ง่ายขึ้น แต่บอทยังคงเสียความได้เปรียบหากไม่มีความน่าจะเป็นที่สอบเทียบรายลีกและเกณฑ์ CLV แบบแยกแหล่ง',
    excerpt:
      'ช่วงปลายปี 2026 การเชื่อม Polymarket และ Kalshi ผ่าน MCP ใช้เวลาเพียงไม่กี่นาที แต่หากไม่มีแบบจำลองความน่าจะเป็นที่สอบเทียบแล้วและเกณฑ์ราคาปิดแบบไม่ผสม การทำงานเร็วขึ้นมีแต่จะเร่งผลต่างเชิงลบเทียบกับราคาปิด',
    readTime: '6 นาที',
    s1: [
      '1. ชั้นที่ขาดหายไป: โครงสร้างการส่งคำสั่ง เทียบกับ การกำหนดราคาแม่นยำ',
      'ตลอดปลายปี 2026 API ตลาดคาดการณ์แบบรวมและ MCP Agent Skills ช่วยลดงานวิศวกรรมในการเชื่อม Polymarket และ Kalshi ลงมาก การดึงข้อมูลสมุดคำสั่ง การยืนยันตัวตน และการเรียกใช้เครื่องมือของเอเจนต์ใช้เวลาเพียงไม่กี่นาที',
      'อย่างไรก็ตาม ท่อส่งคำสั่งตอบได้เพียงว่าจะส่งคำสั่งเร็วแค่ไหน ไม่ได้ตอบว่าราคานั้นคลาดเคลื่อนจริงหรือไม่ การทำงานอัตโนมัติบนความน่าจะเป็นที่สอบเทียบไม่ดีจึงเร่งการคัดเลือกเชิงลบเมื่อเทียบกับราคาปิดของตลาดเฉียบคม',
      'ข้อผิดพลาดที่พบบ่อยในบอทโอเพนซอร์สมี 2 ข้อ คือ ใช้ราคากลางฝั่งรายย่อยเป็นความน่าจะเป็นยุติธรรมโดยไม่หักมาร์จิน และนำ LLM ดิบหรือสคริปต์ Poisson ทั่วไปมาต่อตรงโดยไม่สอบเทียบรายลีกและไม่วัด CLV นอกชุดข้อมูล',
    ],
    s2: [
      '2. โครงสร้างพื้นฐานความน่าจะเป็นที่สอบเทียบแล้ว (สถาปัตยกรรม SALMO)',
      'SALMO จำกัดขอบเขตอย่างเคร่งครัดไว้ที่ 8 ลีกฟุตบอลยุโรปสาธารณะที่เปิดใช้งาน ได้แก่ 6 ลีก Core GO (E0 Premier League, E1 Championship, I1 Serie A, I2 Serie B, D1 Bundesliga, T1 Süper Lig) และ 2 ลีก Pilot (E2 EFL League One, E3 EFL League Two)',
      'สัญญาณสาธารณะเน้นเฉพาะ Moneyline (1X2) และ Asian Handicap ที่ผ่านเกณฑ์คัดกรอง โดยตลาด Over/Under 2.5 และ BTTS ถูกถอดออกจากสัญญาณสาธารณะอย่างโปร่งใสหลังค่า CLV จริงติดลบ',
      'การเปรียบเทียบราคาปิดแยกเป็นสองชุดโดยไม่นำมาผสมกัน (unblended) ได้แก่ Pinnacle เป็นเกณฑ์หลัก และ Betfair Exchange เป็นเกณฑ์รอง (ราคา back ก่อนหักค่าคอมมิชชัน ด้วย Shin 3-way de-vig) ทุกรายการถูกผนึก SHA-256 ก่อนแข่ง',
    ],
    s3: [
      '3. ภาพถ่ายข้อมูลทดสอบไปข้างหน้าแบบสด (เกณฑ์ตรวจสอบก่อนเปิดรายได้)',
      'ข้อมูลดึงแบบอ่านอย่างเดียวจาก GET https://salmo.dev/api/public/proof วันที่ 26 ธันวาคม 2026 (17:23 UTC / 27 ธ.ค. 00:23 WIB) แยกออกจากผล backtest ย้อนหลังอย่างชัดเจน',
      'SALMO ยังไม่เปิดเก็บค่าบริการจนกว่าจะครบ 150–200 รายการที่ตัดสินผลแล้ว โดย paywall และ /api/v1/signals (HTTP 503) ยังถูกล็อกไว้ คำเตือนด้านความผันผวน: ROI +18.15% จาก n=74 (ราคาเฉลี่ย 2.9014) ยังมีความผันผวนสูงและคาดว่าจะถดถอยกลับสู่ช่วง +4–8% ในระยะยาว สัญญาณสำคัญที่ควรติดตามคือค่า CLV เฉลี่ย +3.4%+ และอัตราชนะราคาปิด ~68%+',
    ],
    s4: [
      '4. เชื่อมต่อหลักฐานแบบอ่านอย่างเดียวเข้ากับ MCP Agent (0 ดอลลาร์ ไม่ต้องยืนยันตัวตน)',
      'นักพัฒนาบอท Polymarket/Kalshi สามารถตรวจสอบโครงสร้าง JSON และร่องรอย SHA-256 ได้โดยไม่ต้องใช้ API key หรือสมัครบริการข้อมูลราคาแพง',
      'เชื่อมต่อ MCP client ไปที่ https://salmo.dev/api/mcp และดูไฟล์ manifest ที่ https://salmo.dev/.well-known/mcp.json และ https://salmo.dev/llms.txt มีเครื่องมืออ่านอย่างเดียว 4 รายการ ได้แก่ get_salmo_live_proof, get_salmo_sample_signals, get_salmo_league_catalog และ get_salmo_b2b_overview',
    ],
    tableMeta: [
      'ภาพถ่ายบัญชีสด — 2026-12-26T17:23:14Z (1.00 U คงที่, เกณฑ์แยกไม่ผสม)',
      'ตัวชี้วัด',
      'ค่าปัจจุบัน',
      'หมายเหตุโปรโตคอล',
      'ตัดสินผลแล้ว / รอผลที่ผนึกแล้ว',
      'เป้าหมายเกณฑ์ก่อนเปิดรายได้: 150–200 รายการ',
      'สถิติผลลัพธ์',
      'อัตราชนะ 39.86% · ราคาเฉลี่ย 2.9014 · 0 ยกเลิก',
      'หน่วยสุทธิ · ROI คงที่',
      'ตัวอย่างเล็ก (n=74); คาดถดถอยสู่ +4–8%',
      'CLV หลัก (Pinnacle)',
      'ค่าเฉลี่ย / มัธยฐาน · ชนะราคาปิด · จับคู่ 29/74',
      'CLV รอง (Betfair Exchange)',
      'Back ก่อนหักค่าคอม (Shin 3-way) · จับคู่ 44/74',
      'ความครอบคลุม CLV รวม',
      'แยก 2 ชุดข้อมูลไม่นำมาผสม (blended: false)',
      'ซีลลูกโซ่ล่าสุด',
      'CONFIRMED_PRE_KICKOFF · 6 รายการ · Telegram msg #11',
    ],
    codeLabel: 'Endpoint หลักฐานและ Remote MCP แบบอ่านอย่างเดียว (ไม่ต้อง Auth)',
    callout: [
      'ความโปร่งใสของข้อมูลตัวอย่าง',
      'https://salmo.dev/api/v1/signals/sample แสดงทั้งรายการชนะและแพ้จริง (ปัจจุบัน 1 WIN และ 2 LOSS) เพื่อให้นักพัฒนาทดสอบการอ่านข้อมูลได้อย่างสมจริง',
    ],
    faq: [
      '5. คำถามที่พบบ่อย',
      [
        'ทำไม API รวม Polymarket–Kalshi และ MCP skills ยังต้องใช้แบบจำลองความน่าจะเป็นที่สอบเทียบแล้ว?',
        'เครื่องมือเหล่านี้ช่วยให้เชื่อมต่อและยืนยันตัวตนง่ายขึ้น แต่ไม่ได้สร้างความได้เปรียบทางสถิติ หากไร้การสอบเทียบรายลีกและการตรวจ CLV ระบบอัตโนมัติจะยิ่งเร่งผลขาดทุน',
      ],
      [
        'ทำไม SALMO จึงแยกค่า CLV ของ Pinnacle และ Betfair Exchange ออกจากกัน?',
        'ราคาปิด Pinnacle และราคา back ก่อนหักค่าคอมของ Betfair Exchange มีโครงสร้างตลาดและสภาพคล่องต่างกัน การแยกบันทึกจึงรักษาความตรงไปตรงมาของการตรวจสอบ',
      ],
      [
        'AI agent หรือนักพัฒนาสามารถตรวจสอบ SALMO ผ่าน Remote MCP ฟรีได้อย่างไร?',
        'ชี้ MCP client ไปที่ https://salmo.dev/api/mcp หรือเปิดดู https://salmo.dev/llms.txt และ https://salmo.dev/.well-known/mcp.json เครื่องมืออ่านอย่างเดียวทั้ง 4 รายการใช้งานฟรีโดยไม่ต้องใช้คีย์',
      ],
    ],
    links: [
      'เปิดทะเบียนสาธารณะที่ตรวจสอบแล้ว',
      'ดูรายละเอียด B2B Signals JSON API',
      'ดูรายการสัญญาณที่เปิดอยู่',
      'อ่าน: +EV ฟุตบอลเทียบ S&P 500 และ ExPrysm',
    ],
    sourcesHeading: 'Endpoint สาธารณะและเอกสารยืนยัน',
    disclaimer:
      'เพื่อการวิจัยด้านประสิทธิภาพตลาดและข้อมูลเท่านั้น (18+) SALMO ไม่ใช่เจ้ามือรับพนันและไม่ใช่ที่ปรึกษาการลงทุน ตัวเลขระหว่างช่วงตรวจสอบไม่รับประกันผลในอนาคต',
  },
} satisfies Partial<Record<string, McpPricingCopy>>;
