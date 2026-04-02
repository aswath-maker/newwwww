from flask import Flask, render_template, request, redirect, url_for
import requests
from bs4 import BeautifulSoup
from difflib import ndiff
import boto3
import datetime

app = Flask(__name__)

# AWS (use keys OR aws configure)
BUCKET_NAME = "your-bucket-name"
TOPIC_ARN = "your-topic-arn"


def fetch_clean_text(url):
    headers = {"User-Agent": "Mozilla/5.0"}
    html = requests.get(url, headers=headers).text

    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text()
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join([line for line in lines if line])


def save_previous(content):
    with open("previous.txt", "w", encoding="utf-8") as f:
        f.write(content)


def load_previous():
    try:
        with open("previous.txt", "r", encoding="utf-8") as f:
            return f.read()
    except:
        return ""


def classify_changes(added, removed):
    total = len(added) + len(removed)

    if total == 0:
        return "NO CHANGE"
    if total < 10:
        return "MINOR"
    return "MAJOR"


def upload_to_s3(content):
    try:
        s3 = boto3.client("s3")
        key = f"versions/{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt"
        s3.put_object(Bucket=BUCKET_NAME, Key=key, Body=content)
        print("Uploaded to S3")
    except Exception as e:
        print("S3 Error:", e)


def send_alert(status, url):
    try:
        if "MAJOR" in status:
            sns = boto3.client("sns")
            sns.publish(
                TopicArn=TOPIC_ARN,
                Message=f"MAJOR change detected on {url}",
                Subject="Website Alert"
            )
            print("Alert sent")
    except Exception as e:
        print("SNS Error:", e)


@app.route("/")
def home():
    return redirect("/3dsu9ygg5f.execute-api.us-east-1.amazonaws.com/default/WebsiteMonitorFunction")


@app.route("/3dsu9ygg5f.execute-api.us-east-1.amazonaws.com/default/WebsiteMonitorFunction", methods=["GET", "POST"])
def index():
    added, removed = [], []
    status = None

    if request.method == "POST":
        url = request.form["url"]

        new_content = fetch_clean_text(url)
        old_content = load_previous()

        diff = list(ndiff(old_content.splitlines(), new_content.splitlines()))

        added = [d[2:] for d in diff if d.startswith("+ ")]
        removed = [d[2:] for d in diff if d.startswith("- ")]

        status = classify_changes(added, removed)

        save_previous(new_content)
        upload_to_s3(new_content)
        send_alert(status, url)

    return render_template("index.html", added=added, removed=removed, status=status)


if __name__ == "__main__":
    app.run(debug=True)
