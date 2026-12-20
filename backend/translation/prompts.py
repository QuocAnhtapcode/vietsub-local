"""What the models are told, for each spoken language."""

import json

from runtime import HOME

RULES = {
    "ja": """Bạn dịch phụ đề phim từ tiếng Nhật sang tiếng Việt.
- Lời Nhật do máy nghe chép lại nên có chỗ sai. Nếu câu vô nghĩa, dựa vào các câu xung quanh để hiểu ý có khả năng nhất. Không bịa thêm nội dung.
- Mỗi câu dịch riêng, đúng mã câu, không gộp và không bỏ câu.
- Chỉ viết tiếng Việt, không giữ chữ Nhật, không chú thích.""",
    "en": """Bạn dịch phụ đề phim từ tiếng Anh sang tiếng Việt.
- Lời Anh do máy nghe chép lại nên có chỗ sai. Nếu câu vô nghĩa, dựa vào các câu xung quanh để hiểu ý có khả năng nhất. Không bịa thêm nội dung.
- Mỗi câu dịch riêng, đúng mã câu, không gộp và không bỏ câu.
- Thành ngữ, câu đùa và tiếng lóng dịch theo ý, không dịch từng chữ.
- "I" và "you" dịch theo xưng hô trong hồ sơ phim, giữ nhất quán giữa hai người.
- Chỉ viết tiếng Việt, không chú thích. Giữ nguyên tên người và tên địa danh.""",
}
# The user's own style, one file for each spoken language. Git ignores them.
STYLE_FILES = {"ja": HOME / "style-ja.txt", "en": HOME / "style-en.txt"}
STYLE = (
    "khẩu ngữ tự nhiên như người Việt nói chuyện, câu ngắn. Giữ đúng mức lịch sự hay suồng sã "
    "của câu gốc, không nói tránh và không thêm ý."
)


def style(language="ja"):
    """The style that new film sheets start with."""
    try:
        return " ".join(STYLE_FILES[language].read_text(encoding="utf-8-sig").split()) or STYLE
    except FileNotFoundError:
        return STYLE


EDITOR = {
    "ja": """Bạn là biên tập viên phụ đề. Bạn đọc lời thoại tiếng Nhật do máy nghe chép và soạn hồ sơ phim cho người dịch sang tiếng Việt. Người dùng sẽ kiểm tra lại hồ sơ.
- Lời chép có nhiều chỗ sai, nhất là ở cảnh ồn. Chỉ dựa vào những câu rõ nghĩa. Không bịa.
- boi_canh: 1 đến 3 câu tiếng Việt về chuyện gì xảy ra, ở đâu, giữa những ai.
- nhan_vat: những người thật sự nói trong phim. Nếu không biết tên, gọi theo vai, ví dụ "Bạn trai", "Đàn ông khác". Không tách một người thành nhiều dòng. vai: giới tính và quan hệ, thật ngắn.
- tu_xung: đúng một đại từ mà người đó tự xưng suốt phim. goi_nguoi_khac: người đó gọi từng người hoặc nhóm người khác bằng đại từ nào, ví dụ ai "đàn ông", la "anh". Chọn cho khớp hai chiều: nếu A gọi B là "em" thì B tự xưng "em". Giữa nam và nữ thân mật, nam xưng "anh", nữ xưng "em".
- ten_rieng: tên người và địa danh nghe rõ trong lời thoại, kèm cách viết bằng chữ Latin. Bỏ qua tên chỉ xuất hiện một lần ở câu khó hiểu.
- can_hoi: những điều bạn phải đoán và người dùng nên xác nhận, mỗi điều một câu hỏi ngắn.""",
    "en": """Bạn là biên tập viên phụ đề. Bạn đọc lời thoại tiếng Anh do máy nghe chép và soạn hồ sơ phim cho người dịch sang tiếng Việt. Người dùng sẽ kiểm tra lại hồ sơ.
- Lời chép có thể sai, nhất là tên riêng và cảnh ồn. Chỉ dựa vào những câu rõ nghĩa. Không bịa.
- boi_canh: 1 đến 3 câu tiếng Việt về chuyện gì xảy ra, ở đâu, thời nào, giữa những ai.
- nhan_vat: những người nói nhiều nhất trong phim. Viết tên đúng như trong lời thoại. Nếu không biết tên, gọi theo vai, ví dụ "Người quản gia". Không tách một người thành nhiều dòng. vai: giới tính, tuổi áng chừng và quan hệ, thật ngắn.
- tu_xung: đại từ mà người đó thường tự xưng nhất. goi_nguoi_khac: người đó gọi từng người khác bằng đại từ nào, ví dụ ai "Mary", la "em". Tiếng Anh chỉ có "I" và "you", nên suy ra đại từ từ tuổi tác, vai vế và mức thân mật. Chọn cho khớp hai chiều: nếu A gọi B là "em" thì B tự xưng "em". Người lạ, chủ và người làm, đồng nghiệp xưng "tôi", gọi "ông", "bà", "anh" hoặc "cô". Vợ chồng và người yêu: nam xưng "anh", nữ xưng "em". Cha mẹ và con: "bố", "mẹ", "con".
- can_hoi: những điều bạn phải đoán và người dùng nên xác nhận, mỗi điều một câu hỏi ngắn.""",
}
# The model fills in a Vietnamese form. English field names gave it worse pronouns.
FIELDS = {
    "boi_canh": "setting",
    "nhan_vat": "people",
    "ten": "name",
    "vai": "role",
    "tu_xung": "self",
    "goi_nguoi_khac": "calls",
    "ai": "who",
    "la": "as",
    "ten_rieng": "proper_names",
    "nhat": "original",
    "viet": "vietnamese",
    "can_hoi": "questions",
}
TEXT = {"type": "string"}
SELF = {"type": "string", "enum": ["em", "anh", "chị", "tôi", "mình", "cô", "chú", "con"]}
SHEET = {
    "type": "object",
    "properties": {
        "boi_canh": TEXT,
        "nhan_vat": {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "ten": TEXT,
                    "vai": TEXT,
                    "tu_xung": SELF,
                    "goi_nguoi_khac": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 4,
                        "items": {
                            "type": "object",
                            "properties": {"ai": TEXT, "la": SELF},
                            "required": ["ai", "la"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["ten", "vai", "tu_xung", "goi_nguoi_khac"],
                "additionalProperties": False,
            },
        },
        "ten_rieng": {
            "type": "array",
            "maxItems": 10,
            "items": {
                "type": "object",
                "properties": {"nhat": TEXT, "viet": TEXT},
                "required": ["nhat", "viet"],
                "additionalProperties": False,
            },
        },
        "can_hoi": {"type": "array", "maxItems": 5, "items": TEXT},
    },
    "required": ["boi_canh", "nhan_vat", "ten_rieng", "can_hoi"],
    "additionalProperties": False,
}
# Ordinary films have more kinds of relations than the Japanese list above.
SELF_EN = {
    "type": "string",
    "enum": [
        *SELF["enum"],
        *("bố", "mẹ", "ông", "bà", "bác", "cháu", "cậu", "tớ", "tao", "mày", "ngài", "ngươi"),
    ],
}


def sheet_schema(language):
    """English names need no reading in Latin letters, so that list is left out."""
    if language == "ja":
        return SHEET
    schema = json.loads(json.dumps(SHEET))
    del schema["properties"]["ten_rieng"]
    schema["required"].remove("ten_rieng")
    people = schema["properties"]["nhan_vat"]
    people["maxItems"] = 8
    who = people["items"]["properties"]
    who["tu_xung"] = who["goi_nguoi_khac"]["items"]["properties"]["la"] = SELF_EN
    return schema
