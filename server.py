# app.py
from flask import Flask, render_template, request
import requests
import re
import json
from datetime import datetime, timezone, timedelta
from dateutil import parser as date_parser

app = Flask(__name__)

# --- Helpers ---
def human_readable_views(view_count):
    try:
        num = int(view_count)
        if num >= 1_000_000_000:
            return f"{num/1_000_000_000:.1f}B Views"
        elif num >= 1_000_000:
            return f"{num/1_000_000:.1f}M Views"
        elif num >= 1_000:
            return f"{num/1_000:.1f}K Views"
        else:
            return f"{num} Views"
    except:
        return view_count

def human_readable_date(upload_date):
    try:
        upload_dt = date_parser.parse(upload_date)
        now = datetime.now(timezone.utc)
        diff = now - upload_dt

        days = diff.days
        if days == 0:
            return "Posted today"
        elif days == 1:
            return "Posted 1 day ago"
        elif days < 7:
            return f"Posted {days} days ago"
        elif days < 30:
            weeks = days // 7
            return f"Posted {weeks} week{'s' if weeks > 1 else ''} ago"
        elif days < 365:
            months = days // 30
            return f"Posted {months} month{'s' if months > 1 else ''} ago"
        else:
            years = days // 365
            return f"Posted {years} year{'s' if years > 1 else ''} ago"
    except:
        return f"Posted on {upload_date}"

def format_duration(seconds):
    return str(timedelta(seconds=int(seconds)))

# --- Get video info by ID ---
def get_video_info(video_id):
    url = f"https://www.youtube.com/watch?v={video_id}"
    response = requests.get(url)
    if response.status_code != 200:
        return None

    html = response.text
    match = re.search(r"var ytInitialPlayerResponse = ({.*?});", html)
    if not match:
        return None

    data = json.loads(match.group(1))
    video_details = data.get('videoDetails', {})
    microformat = data.get('microformat', {}).get('playerMicroformatRenderer', {})

    duration_seconds = int(video_details.get('lengthSeconds', 0))
    formatted_duration = format_duration(duration_seconds)
    upload_date = microformat.get('uploadDate', '')

    thumbnails = video_details.get("thumbnail", {}).get("thumbnails", [])
    thumbnail_url = thumbnails[-1]["url"] if thumbnails else None

    return {
        "video_id": video_id,
        "title": video_details.get("title"),
        "description": video_details.get("shortDescription"),
        "channel": video_details.get("author"),
        "views": human_readable_views(video_details.get("viewCount", "0")),
        "duration": formatted_duration,
        "upload_date": human_readable_date(upload_date),
        "thumbnail": thumbnail_url
    }

# --- Search YouTube ---
def search_youtube(query, max_results=10):
    search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    response = requests.get(search_url)
    if response.status_code != 200:
        return []

    html = response.text
    match = re.search(r"var ytInitialData = ({.*?});", html)
    if not match:
        return []

    data = json.loads(match.group(1))
    videos = []

    contents = data.get("contents", {}) \
        .get("twoColumnSearchResultsRenderer", {}) \
        .get("primaryContents", {}) \
        .get("sectionListRenderer", {}) \
        .get("contents", [])

    for content in contents:
        items = content.get("itemSectionRenderer", {}).get("contents", [])
        for item in items:
            video_data = item.get("videoRenderer")
            if not video_data:
                continue

            video_id = video_data.get("videoId")
            title = video_data.get("title", {}).get("runs", [{}])[0].get("text")
            description = video_data.get("descriptionSnippet", {}).get("runs", [{}])[0].get("text", "")
            duration = video_data.get("lengthText", {}).get("simpleText", "")

            view_text = video_data.get("viewCountText", {}).get("simpleText", "")
            published_time = video_data.get("publishedTimeText", {}).get("simpleText", "")

            thumbnails = video_data.get("thumbnail", {}).get("thumbnails", [])
            thumbnail_url = thumbnails[-1]["url"] if thumbnails else None

            badges = [b.get("metadataBadgeRenderer", {}).get("label", "") for b in video_data.get("badges", [])]
            if "SHORTS" in badges or (duration and ":" in duration and int(duration.split(":")[0]) < 1):
                video_type = "Short"
            else:
                video_type = "Video"

            owner_text = video_data.get("ownerText", {}).get("runs", [{}])[0]
            channel_name = owner_text.get("text")
            channel_thumbnail = video_data.get("channelThumbnailSupportedRenderers", {}) \
                .get("channelThumbnailWithLinkRenderer", {}) \
                .get("thumbnail", {}).get("thumbnails", [{}])[-1].get("url")

            videos.append({
                "video_id": video_id,
                "type": video_type,
                "title": title,
                "description": description,
                "channel": channel_name,
                "views": human_readable_views(view_text),
                "duration": duration,
                "upload_date": human_readable_date(published_time),
                "thumbnail": thumbnail_url,
                "profile_image": channel_thumbnail
            })

            if len(videos) >= max_results:
                return videos

    return videos

if __name__ == "__main__":
    app.run(debug=True, port=0)  # 0 lets the OS choose a free port


# --- Flask Routes ---
@app.route("/", methods=["GET", "POST"])
def home():
    results = []
    if request.method == "POST":
        query = request.form.get("query")
        results = search_youtube(query, max_results=20)
    return render_template("index.html", videos=results)

@app.route("/video/<video_id>")
def video(video_id):
    info = get_video_info(video_id)
    return render_template("video.html", video=info)

if __name__ == "__main__":
    app.run(debug=True)
