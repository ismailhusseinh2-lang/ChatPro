from flask import Flask, request, jsonify, render_template_string
from flask_socketio import SocketIO, emit, join_room
from pathlib import Path
import sqlite3

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-local-chatpro-secret"
socketio = SocketIO(app, cors_allowed_origins="*")

BASE = Path(__file__).resolve().parent
USERS_DB = BASE / "users.db"
MESSAGES_DB = BASE / "private_chat.db"


def init_db():
    with sqlite3.connect(MESSAGES_DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                receiver TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()


def get_users():
    with sqlite3.connect(USERS_DB) as db:
        rows = db.execute(
            "SELECT username FROM users ORDER BY username"
        ).fetchall()
    return [row[0] for row in rows]


@app.route("/")
def home():
    user = request.args.get("user", "")
    return render_template_string(PAGE, current_user=user)


@app.route("/users")
def users():
    try:
        return jsonify(get_users())
    except Exception:
        return jsonify([])


@app.route("/messages")
def messages():
    sender = request.args.get("sender", "")
    receiver = request.args.get("receiver", "")

    with sqlite3.connect(MESSAGES_DB) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT id, sender, receiver, message, created_at
            FROM messages
            WHERE
                (sender = ? AND receiver = ?)
                OR
                (sender = ? AND receiver = ?)
            ORDER BY id
        """, (sender, receiver, receiver, sender)).fetchall()

    return jsonify([dict(row) for row in rows])


@app.route("/send", methods=["POST"])
def send():
    data = request.get_json(silent=True) or {}

    sender = str(data.get("sender", "")).strip()
    receiver = str(data.get("receiver", "")).strip()
    message = str(data.get("message", "")).strip()

    if not sender or not receiver or not message:
        return jsonify({"error": "الرجاء تعبئة الرسالة"}), 400

    try:
        registered = get_users()
    except Exception:
        return jsonify({"error": "تعذر قراءة الحسابات"}), 500

    if sender not in registered or receiver not in registered:
        return jsonify({"error": "الحساب غير موجود"}), 400

    with sqlite3.connect(MESSAGES_DB) as db:
        db.execute("""
            INSERT INTO messages (sender, receiver, message, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (sender, receiver, message))
        db.commit()

    return jsonify({"success": True})


# Socket.IO: مكالمات وإشارات WebRTC
@socketio.on("connect")
def socket_connect(auth=None):
    username = request.args.get("user", "").strip()
    try:
        registered = get_users()
    except Exception:
        return False

    if username not in registered:
        return False

    join_room(username)
    emit("socket_ready", {"user": username})


@socketio.on("call_offer")
def call_offer(data):
    data = data or {}
    caller = request.args.get("user", "").strip()
    target = str(data.get("to", "")).strip()

    if target not in get_users() or target == caller:
        return

    emit("incoming_call", {
        "from": caller,
        "offer": data.get("offer"),
        "call_type": data.get("call_type", "audio")
    }, room=target)


@socketio.on("call_answer")
def call_answer(data):
    data = data or {}
    caller = request.args.get("user", "").strip()
    target = str(data.get("to", "")).strip()

    if target not in get_users():
        return

    emit("call_answer", {
        "from": caller,
        "answer": data.get("answer")
    }, room=target)


@socketio.on("call_ice")
def call_ice(data):
    data = data or {}
    sender = request.args.get("user", "").strip()
    target = str(data.get("to", "")).strip()

    if target not in get_users():
        return

    emit("call_ice", {
        "from": sender,
        "candidate": data.get("candidate")
    }, room=target)


@socketio.on("call_reject")
def call_reject(data):
    data = data or {}
    sender = request.args.get("user", "").strip()
    target = str(data.get("to", "")).strip()

    if target in get_users():
        emit("call_rejected", {"from": sender}, room=target)


@socketio.on("call_hangup")
def call_hangup(data):
    data = data or {}
    sender = request.args.get("user", "").strip()
    target = str(data.get("to", "")).strip()

    if target in get_users():
        emit("call_hangup", {"from": sender}, room=target)


PAGE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ChatPro</title>
<script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>

<style>
* { box-sizing: border-box; }
body {
    margin: 0; background: #071426; color: white;
    font-family: Tahoma, Arial, sans-serif;
}
.app { display: flex; height: 100vh; overflow: hidden; }
.sidebar {
    width: 300px; min-width: 250px; background: #10243e;
    border-left: 1px solid #203c5e; display: flex; flex-direction: column;
}
.logo {
    padding: 22px; font-size: 25px; font-weight: bold;
    color: #55aaff; border-bottom: 1px solid #203c5e;
}
.profile { padding: 15px; color: #b9cce2; border-bottom: 1px solid #203c5e; }
.section-title { padding: 17px 15px 8px; color: #8db9e8; }
.friends { overflow-y: auto; flex: 1; }
.friend {
    padding: 15px; cursor: pointer; display: flex; align-items: center;
    gap: 12px; border-bottom: 1px solid #1c3552; transition: .2s;
}
.friend:hover, .friend.active { background: #1b426d; }
.avatar {
    width: 42px; height: 42px; border-radius: 50%; background: #287bd0;
    display: flex; align-items: center; justify-content: center; font-size: 20px;
}
.friend-name { font-size: 15px; }
.chat { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.chat-header {
    min-height: 75px; background: #10243e; border-bottom: 1px solid #203c5e;
    display: flex; align-items: center; justify-content: space-between;
    gap: 10px; padding: 12px 18px; font-size: 18px;
}
.call-buttons { display: flex; gap: 8px; }
.call-buttons button, .call-actions button {
    border: 0; border-radius: 22px; padding: 10px 13px;
    color: white; cursor: pointer; background: #1769aa;
}
.call-buttons button:disabled { opacity: .4; cursor: not-allowed; }
.chat-content {
    flex: 1; padding: 20px; overflow-y: auto; display: flex;
    flex-direction: column; gap: 12px;
    background: radial-gradient(circle at center, #10243e 0%, #071426 80%);
}
.message {
    padding: 12px 16px; max-width: 75%; border-radius: 15px;
    line-height: 1.7; overflow-wrap: anywhere;
}
.mine { align-self: flex-start; background: #1769aa; border-bottom-left-radius: 3px; }
.theirs { align-self: flex-end; background: #203a58; border-bottom-right-radius: 3px; }
.message small { display: block; color: #c2d9f0; font-size: 10px; margin-top: 5px; }
.welcome { margin: auto; text-align: center; color: #8db9e8; font-size: 19px; }
.input-area { padding: 15px; display: flex; gap: 10px; background: #10243e; }
.input-area input {
    flex: 1; min-width: 0; padding: 14px; border: 1px solid #31577e;
    border-radius: 25px; background: #071426; color: white; outline: none; font-size: 15px;
}
.input-area button {
    border: none; border-radius: 25px; padding: 0 24px;
    background: #1684df; color: white; cursor: pointer; font-size: 15px;
}
.call-panel {
    display: none; padding: 12px; background: #0b1d32;
    border-bottom: 1px solid #31577e; text-align: center;
}
.video-area { display: flex; justify-content: center; gap: 10px; flex-wrap: wrap; }
.video-area video {
    width: min(42%, 300px); min-width: 130px; max-height: 220px;
    background: #000; border-radius: 12px;
}
.call-status { color: #b9d8f5; margin: 8px; }
.call-actions { display: flex; justify-content: center; gap: 8px; flex-wrap: wrap; }
.call-actions .end { background: #c62828; }
.call-actions .accept { background: #16834a; }
.call-actions .reject { background: #b3261e; }
@media(max-width:650px) {
    .sidebar { width: 108px; min-width: 108px; }
    .logo { font-size: 17px; padding: 15px 5px; text-align: center; }
    .profile { font-size: 11px; padding: 10px 5px; overflow-wrap: anywhere; }
    .friend { flex-direction: column; padding: 12px 4px; text-align: center; }
    .friend-name { font-size: 12px; overflow-wrap: anywhere; }
    .section-title { font-size: 12px; padding: 12px 5px; }
    .chat-header { font-size: 14px; padding: 10px; flex-wrap: wrap; }
    .call-buttons button { padding: 8px; font-size: 12px; }
    .message { max-width: 90%; }
    .input-area { padding: 8px; }
    .input-area button { padding: 0 14px; }
}
</style>
</head>

<body>
<div class="app">
    <aside class="sidebar">
        <div class="logo">💬 ChatPro</div>
        <div class="profile">حسابك: <strong id="myName"></strong></div>
        <div class="section-title">👥 الأصدقاء</div>
        <div class="friends" id="friends">جاري تحميل الأصدقاء...</div>
    </aside>

    <main class="chat">
        <div class="chat-header">
            <div id="chatHeader">اختر صديقاً لبدء المحادثة</div>
            <div class="call-buttons">
                <button id="audioCallButton" onclick="startCall('audio')" disabled>📞 صوت</button>
                <button id="videoCallButton" onclick="startCall('video')" disabled>📹 فيديو</button>
            </div>
        </div>

        <div class="call-panel" id="callPanel">
            <div class="call-status" id="callStatus">المكالمة</div>
            <div class="video-area">
                <video id="remoteVideo" autoplay playsinline></video>
                <video id="localVideo" autoplay muted playsinline></video>
            </div>
            <div class="call-actions" id="callActions">
                <button onclick="toggleMicrophone()">🎙️ كتم/فتح الصوت</button>
                <button onclick="toggleCamera()">📷 تشغيل/إيقاف الكاميرا</button>
                <button class="end" onclick="endCall()">إنهاء المكالمة</button>
            </div>
        </div>

        <div class="call-panel" id="incomingPanel">
            <div class="call-status" id="incomingText">اتصال وارد</div>
            <div class="call-actions">
                <button class="accept" onclick="acceptCall()">رد</button>
                <button class="reject" onclick="rejectCall()">رفض</button>
            </div>
        </div>

        <div class="chat-content" id="chatContent">
            <div class="welcome">💙 أهلاً بك في ChatPro<br><br>اختر صديقاً لبدء الدردشة</div>
        </div>

        <div class="input-area">
            <input id="messageInput" type="text" placeholder="اكتب رسالتك هنا..." disabled>
            <button id="sendButton" onclick="sendMessage()" disabled>إرسال</button>
        </div>
    </main>
</div>

<script>
const currentUser = {{ current_user|tojson }};
let selectedFriend = "";
let socket = null;
let peerConnection = null;
let localStream = null;
let pendingOffer = null;
let currentPeer = "";
let currentCallType = "audio";
let queuedCandidates = [];

document.getElementById("myName").textContent = currentUser;

const rtcConfig = {
    iceServers: [{ urls: "stun:stun.l.google.com:19302" }]
};

function connectCalls() {
    if (typeof io === "undefined") {
        alert("تعذر تحميل مكتبة الاتصال. تأكد من اتصال الإنترنت ثم حدّث الصفحة.");
        return;
    }

    socket = io({ query: { user: currentUser } });

    socket.on("connect", () => console.log("اتصال المكالمات جاهز"));
    socket.on("connect_error", error => console.error("Socket.IO:", error));

    socket.on("incoming_call", data => {
        if (peerConnection || pendingOffer) {
            socket.emit("call_reject", {to: data.from});
            return;
        }
        pendingOffer = data.offer;
        currentPeer = data.from;
        currentCallType = data.call_type || "audio";
        document.getElementById("incomingText").textContent =
            (currentCallType === "video" ? "📹 مكالمة فيديو واردة من " : "📞 مكالمة صوتية واردة من ") + currentPeer;
        document.getElementById("incomingPanel").style.display = "block";
    });

    socket.on("call_answer", async data => {
        if (!peerConnection || data.from !== currentPeer) return;
        await peerConnection.setRemoteDescription(data.answer);
        await applyQueuedCandidates();
        document.getElementById("callStatus").textContent = "المكالمة متصلة مع " + currentPeer;
    });

    socket.on("call_ice", async data => {
        if (data.from !== currentPeer) return;
        if (peerConnection && peerConnection.remoteDescription) {
            try { await peerConnection.addIceCandidate(data.candidate); }
            catch (error) { console.error(error); }
        } else {
            queuedCandidates.push(data.candidate);
        }
    });

    socket.on("call_rejected", data => {
        if (data.from === currentPeer) {
            alert("تم رفض المكالمة");
            cleanupCall();
        }
    });

    socket.on("call_hangup", data => {
        if (data.from === currentPeer) {
            alert("أنهى الطرف الآخر المكالمة");
            cleanupCall();
        }
    });
}

async function createPeerConnection() {
    peerConnection = new RTCPeerConnection(rtcConfig);

    peerConnection.onicecandidate = event => {
        if (event.candidate && socket && currentPeer) {
            socket.emit("call_ice", {
                to: currentPeer,
                candidate: event.candidate
            });
        }
    };

    peerConnection.ontrack = event => {
        document.getElementById("remoteVideo").srcObject = event.streams[0];
    };

    peerConnection.onconnectionstatechange = () => {
        if (peerConnection && peerConnection.connectionState === "failed") {
            alert("تعذر إنشاء الاتصال بين الجهازين. قد تحتاج الشبكة إلى إعداد TURN.");
            cleanupCall();
        }
    };
}

async function getLocalMedia(type) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("المتصفح لا يسمح باستخدام الكاميرا والميكروفون. نحتاج إلى HTTPS آمن.");
    }

    localStream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: type === "video"
    });

    document.getElementById("localVideo").srcObject = localStream;
    document.getElementById("localVideo").style.display = type === "video" ? "block" : "none";
    document.getElementById("remoteVideo").style.display = type === "video" ? "block" : "none";

    return localStream;
}

async function startCall(type) {
    if (!selectedFriend) return alert("اختر صديقاً أولاً");
    if (!socket || !socket.connected) return alert("اتصال المكالمات غير جاهز. حدّث الصفحة.");

    currentPeer = selectedFriend;
    currentCallType = type;

    try {
        const stream = await getLocalMedia(type);
        await createPeerConnection();
        stream.getTracks().forEach(track => peerConnection.addTrack(track, stream));

        const offer = await peerConnection.createOffer();
        await peerConnection.setLocalDescription(offer);

        socket.emit("call_offer", {
            to: currentPeer,
            offer: peerConnection.localDescription,
            call_type: type
        });

        document.getElementById("callPanel").style.display = "block";
        document.getElementById("callStatus").textContent =
            "جارٍ الاتصال بـ " + currentPeer + "...";
    } catch (error) {
        alert("تعذر بدء المكالمة: " + error.message);
        cleanupCall();
    }
}

async function acceptCall() {
    if (!pendingOffer || !currentPeer) return;

    try {
        document.getElementById("incomingPanel").style.display = "none";
        const stream = await getLocalMedia(currentCallType);
        await createPeerConnection();
        stream.getTracks().forEach(track => peerConnection.addTrack(track, stream));

        await peerConnection.setRemoteDescription(pendingOffer);
        await applyQueuedCandidates();

        const answer = await peerConnection.createAnswer();
        await peerConnection.setLocalDescription(answer);

        socket.emit("call_answer", {
            to: currentPeer,
            answer: peerConnection.localDescription
        });

        pendingOffer = null;
        document.getElementById("callPanel").style.display = "block";
        document.getElementById("callStatus").textContent = "متصل مع " + currentPeer;
    } catch (error) {
        alert("تعذر الرد على المكالمة: " + error.message);
        cleanupCall();
    }
}

async function applyQueuedCandidates() {
    if (!peerConnection || !peerConnection.remoteDescription) return;
    for (const candidate of queuedCandidates) {
        try { await peerConnection.addIceCandidate(candidate); }
        catch (error) { console.error(error); }
    }
    queuedCandidates = [];
}

function rejectCall() {
    if (socket && currentPeer) socket.emit("call_reject", {to: currentPeer});
    pendingOffer = null;
    currentPeer = "";
    document.getElementById("incomingPanel").style.display = "none";
}

function toggleMicrophone() {
    if (!localStream) return;
    localStream.getAudioTracks().forEach(track => track.enabled = !track.enabled);
}

function toggleCamera() {
    if (!localStream) return;
    localStream.getVideoTracks().forEach(track => track.enabled = !track.enabled);
}

function endCall() {
    if (socket && currentPeer) socket.emit("call_hangup", {to: currentPeer});
    cleanupCall();
}

function cleanupCall() {
    if (peerConnection) {
        peerConnection.close();
        peerConnection = null;
    }
    if (localStream) {
        localStream.getTracks().forEach(track => track.stop());
        localStream = null;
    }
    document.getElementById("localVideo").srcObject = null;
    document.getElementById("remoteVideo").srcObject = null;
    document.getElementById("callPanel").style.display = "none";
    document.getElementById("incomingPanel").style.display = "none";
    document.getElementById("localVideo").style.display = "block";
    document.getElementById("remoteVideo").style.display = "block";
    pendingOffer = null;
    currentPeer = "";
    queuedCandidates = [];
}

async function loadFriends() {
    const box = document.getElementById("friends");
    try {
        const response = await fetch("/users");
        const users = await response.json();
        box.replaceChildren();

        users.filter(name => name !== currentUser).forEach(name => {
            const item = document.createElement("div");
            item.className = "friend";
            const avatar = document.createElement("div");
            avatar.className = "avatar";
            avatar.textContent = "👤";
            const label = document.createElement("div");
            label.className = "friend-name";
            label.textContent = name;
            item.append(avatar, label);
            item.onclick = () => openChat(name, item);
            box.appendChild(item);
        });

        if (box.children.length === 0) box.textContent = "لا يوجد أصدقاء حالياً";
    } catch (error) {
        box.textContent = "تعذر تحميل الأصدقاء";
    }
}

function openChat(name, item) {
    selectedFriend = name;
    document.querySelectorAll(".friend").forEach(friend => friend.classList.remove("active"));
    item.classList.add("active");
    document.getElementById("chatHeader").textContent = "👤 المحادثة مع " + name;
    document.getElementById("messageInput").disabled = false;
    document.getElementById("sendButton").disabled = false;
    document.getElementById("audioCallButton").disabled = false;
    document.getElementById("videoCallButton").disabled = false;
    loadMessages();
}

async function loadMessages() {
    if (!selectedFriend) return;
    try {
        const url = "/messages?sender=" + encodeURIComponent(currentUser) +
            "&receiver=" + encodeURIComponent(selectedFriend);
        const response = await fetch(url);
        const messages = await response.json();
        const content = document.getElementById("chatContent");
        content.replaceChildren();

        if (messages.length === 0) {
            const empty = document.createElement("div");
            empty.className = "welcome";
            empty.textContent = "ابدأ أول رسالة 💙";
            content.appendChild(empty);
        }

        messages.forEach(msg => {
            const bubble = document.createElement("div");
            bubble.className = "message " + (msg.sender === currentUser ? "mine" : "theirs");
            const text = document.createElement("div");
            text.textContent = msg.message;
            const time = document.createElement("small");
            time.textContent = msg.sender + " • " + msg.created_at;
            bubble.append(text, time);
            content.appendChild(bubble);
        });
        content.scrollTop = content.scrollHeight;
    } catch (error) {
        console.error(error);
    }
}

async function sendMessage() {
    const input = document.getElementById("messageInput");
    const message = input.value.trim();
    if (!message || !selectedFriend) return;

    const response = await fetch("/send", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
            sender: currentUser,
            receiver: selectedFriend,
            message: message
        })
    });

    if (response.ok) {
        input.value = "";
        await loadMessages();
    } else {
        alert("تعذر إرسال الرسالة");
    }
}

document.getElementById("messageInput").addEventListener("keydown", event => {
    if (event.key === "Enter") sendMessage();
});

connectCalls();
loadFriends();
setInterval(loadFriends, 10000);
setInterval(loadMessages, 2000);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    init_db()
    socketio.run(app, host="0.0.0.0", port=5000, debug=False)
