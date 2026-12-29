
import customtkinter as ctk
import sqlite3
import hashlib
import secrets
import webbrowser
from pathlib import Path

# إعداد التصميم
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# قاعدة البيانات
db_path = Path(__file__).with_name("users.db")
db = sqlite3.connect(db_path)

db.execute("""
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password TEXT NOT NULL,
    salt TEXT NOT NULL
)
""")
db.commit()

# النافذة الرئيسية
app = ctk.CTk()
app.title("Chat Pro")
app.geometry("500x550")
app.resizable(False, False)

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()

def clear_screen():
    for widget in app.winfo_children():
        widget.destroy()

# الصفحة الرئيسية
def show_home(user):
    clear_screen()

    ctk.CTkLabel(
        app,
        text="Chat Pro",
        font=("Arial", 32, "bold")
    ).pack(pady=40)

    ctk.CTkLabel(
        app,
        text=f"مرحباً يا {user}",
        font=("Arial", 22)
    ).pack(pady=25)


    def open_chat():
        from urllib.parse import quote
        url = "http://192.168.100.69:5000/?user=" + quote(user)
        webbrowser.open(url)


    ctk.CTkButton(
        app,
        text="💬 الدخول إلى الدردشة",
        width=280,
        height=45,
        command=open_chat
    ).pack(pady=15)

    ctk.CTkButton(
        app,
        text="تسجيل الخروج",
        width=280,
        command=show_login
    ).pack(pady=10)

# تسجيل الدخول
def show_login():
    clear_screen()

    ctk.CTkLabel(
        app,
        text="Chat Pro",
        font=("Arial", 32, "bold")
    ).pack(pady=35)

    ctk.CTkLabel(
        app,
        text="تسجيل الدخول",
        font=("Arial", 20)
    ).pack(pady=10)

    username = ctk.CTkEntry(
        app,
        placeholder_text="اسم المستخدم",
        width=280
    )
    username.pack(pady=12)

    password = ctk.CTkEntry(
        app,
        placeholder_text="كلمة المرور",
        show="*",
        width=280
    )
    password.pack(pady=12)

    message = ctk.CTkLabel(app, text="")
    message.pack(pady=10)

    def login():
        user = username.get().strip()
        pwd = password.get()

        if not user or not pwd:
            message.configure(text="أدخل بيانات الحساب")
            return

        row = db.execute(
            "SELECT password, salt FROM users WHERE username=?",
            (user,)
        ).fetchone()

        if row and hash_password(pwd, row[1]) == row[0]:
            show_home(user)
        else:
            message.configure(
                text="بيانات الدخول غير صحيحة"
            )

    ctk.CTkButton(
        app,
        text="دخول",
        width=280,
        command=login
    ).pack(pady=12)

    ctk.CTkButton(
        app,
        text="إنشاء حساب جديد",
        width=280,
        command=show_register
    ).pack(pady=8)

# إنشاء حساب
def show_register():
    clear_screen()

    ctk.CTkLabel(
        app,
        text="إنشاء حساب جديد",
        font=("Arial", 28, "bold")
    ).pack(pady=35)

    username = ctk.CTkEntry(
        app,
        placeholder_text="اسم المستخدم",
        width=280
    )
    username.pack(pady=12)

    password = ctk.CTkEntry(
        app,
        placeholder_text="كلمة المرور",
        show="*",
        width=280
    )
    password.pack(pady=12)

    confirm = ctk.CTkEntry(
        app,
        placeholder_text="تأكيد كلمة المرور",
        show="*",
        width=280
    )
    confirm.pack(pady=12)

    message = ctk.CTkLabel(app, text="")
    message.pack(pady=10)

    def register():
        user = username.get().strip()
        pwd = password.get()

        if not user or not pwd:
            message.configure(text="أكمل جميع البيانات")
            return

        if len(user) < 3 or len(user) > 30:
            message.configure(text="اسم المستخدم 3 إلى 30 حرفاً")
            return

        if len(pwd) < 8:
            message.configure(text="كلمة المرور 8 أحرف على الأقل")
            return

        if pwd != confirm.get():
            message.configure(text="كلمتا المرور غير متطابقتين")
            return

        salt = secrets.token_hex(16)
        hashed = hash_password(pwd, salt)

        try:
            db.execute(
                "INSERT INTO users VALUES (?, ?, ?)",
                (user, hashed, salt)
            )
            db.commit()
            show_home(user)

        except sqlite3.IntegrityError:
            message.configure(
                text="اسم المستخدم مستخدم بالفعل"
            )

    ctk.CTkButton(
        app,
        text="إنشاء الحساب",
        width=280,
        command=register
    ).pack(pady=12)

    ctk.CTkButton(
        app,
        text="العودة لتسجيل الدخول",
        width=280,
        command=show_login
    ).pack(pady=8)

# بدء البرنامج
show_login()

app.mainloop()
db.close()
