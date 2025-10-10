from flask import Flask, render_template
import os
import time

app = Flask(__name__)

@app.route("/")
def hello():
    return render_template('index.html') 

@app.route("/metrics")
def metrics():
    # retorna una métrica simple: tiempo de ejecución, timestamp
    return {
        "uptime": time.time()
    }

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
