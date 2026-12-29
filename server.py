def login():
    if session.get("username"):
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        
        try:
            with get_db() as db:
                row = db.execute(
                    "SELECT password, salt, is_banned FROM users WHERE username=%s",
                    (username,)
                ).fetchone()

            if row and hmac.compare_digest(
                hash_password(password, row["salt"]),
                row["password"]
            ):
                if row["is_banned"]:
                    flash("هذا الحساب محظور. لا يمكنك تسجيل الدخول.")
                    return render_template_string(LOGIN_PAGE)

                session.clear()
                session["username"] = username
                session["is_admin"] = (username == "ismail")
                session.permanent = True

                return redirect(url_for("home"))

        except Exception:
            app.logger.exception("Login failed")

        flash("بيانات الدخول غير صحيحة أو تعذر الاتصال.")

    return render_template_string(LOGIN_PAGE)

