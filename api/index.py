from flask import Flask, render_template_string
import threading
import webbrowser
import os

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>My Website</title>

    <style>
        body{
            margin:0;
            padding:0;
            background:#1a1a1a;
            font-family:Arial;
            color:white;
            overflow:hidden;
        }

        .background{
            position:fixed;
            width:100%;
            height:100%;
            background:url('https://i.imgur.com/JYUB0m3.jpeg');
            background-size:cover;
            background-position:center;
            filter:blur(4px) brightness(0.5);
            z-index:-1;
        }

        .container{
            width:700px;
            margin:auto;
            margin-top:80px;
            background:rgba(0,0,0,0.6);
            padding:30px;
            border-radius:20px;
            box-shadow:0 0 25px black;
            text-align:center;
            animation:fade 1s ease;
        }

        h1{
            font-size:55px;
            margin-bottom:10px;
        }

        .section{
            margin-top:25px;
            padding:15px;
            background:rgba(255,255,255,0.05);
            border-radius:15px;
            transition:0.3s;
        }

        .section:hover{
            transform:scale(1.03);
            background:rgba(255,255,255,0.1);
        }

        h2{
            color:#4da6ff;
        }

        p{
            font-size:20px;
        }

        @keyframes fade{
            from{
                opacity:0;
                transform:translateY(30px);
            }
            to{
                opacity:1;
                transform:translateY(0px);
            }
        }
    </style>
</head>

<body>

    <div class="background"></div>

    <!-- Sound -->
    <audio autoplay loop>
        <source src="https://www.myinstants.com/media/sounds/vine-boom.mp3" type="audio/mpeg">
    </audio>

    <div class="container">
        <h1>My Website</h1>

        <div class="section">
            <h2>My Friends</h2>
            <p>
                Jake, Lucas, Noah, Mason
            </p>
        </div>

        <div class="section">
            <h2>What I Code</h2>
            <p>
                Flask Websites, Unity Games, Gorilla Tag Mods, Horror Systems
            </p>
        </div>

        <div class="section">
            <h2>What's My Favorite Thing To Do</h2>
            <p>
                Coding games and hanging out with friends
            </p>
        </div>

        <div class="section">
            <h2>Favorite Color</h2>
            <p>
                Blue 💙
            </p>
        </div>
    </div>

</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")

if __name__ == "__main__":
    threading.Timer(1, open_browser).start()
    app.run(debug=True)
