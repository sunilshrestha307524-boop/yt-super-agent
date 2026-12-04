import json, os, subprocess, sys
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import requests

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
YOUTUBE_TOKEN = os.environ.get("YOUTUBE_TOKEN")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_IDS = os.environ.get("TELEGRAM_CHAT_IDS", "")

client = genai.Client(api_key=GEMINI_API_KEY)


def get_youtube():
  creds = Credentials.from_authorized_user_info(json.loads(YOUTUBE_TOKEN))
  return build("youtube", "v3", credentials=creds)


def get_live_trends():
  try:
    res = requests.get(
        "https://google.com", timeout=10
    )
    titles = [
        line.split("<title>")[1].split("</title>")[0]
        for line in res.text.split("\n")
        if "<title>" in line
    ][1:6]
    return (
        ", ".join(titles)
        if titles
        else "Viral Video Today, Trending Nepal, Trending India"
    )
  except:
    return "Viral Video Today, Trending Nepal, Trending India"


def create_telegram_teaser(video_path):
  teaser_path = "tg_teaser.mp4"
  subprocess.run(
      [
          "ffmpeg",
          "-y",
          "-i",
          video_path,
          "-ss",
          "00:00:02",
          "-t",
          "5",
          "-vf",
          "scale=480:-2",
          "-c:v",
          "libx264",
          "-crf",
          "28",
          teaser_path,
      ],
      stdout=subprocess.DEVNULL,
      stderr=subprocess.DEVNULL,
  )
  return teaser_path if os.path.exists(teaser_path) else None


def boost_on_telegram(video_id, title, video_path=None):
  if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_IDS:
    return
  yt_url = f"https://youtube.com{video_id}"
  caption = (
      "🔥 **अहिले भर्खरै भाइरल भइरहेको रियल भिडियो!** 😱\n\n"
      f"🎬 **{title}**\n\n"
      "👇 पुरा भिडियो हेर्न तलको बटन थिच्नुहोस्!\n"
      "#Nepal #India #ViralVideo #Trending"
  )
  reply_markup = json.dumps({
      "inline_keyboard": [
          [{"text": "▶️ पुरा भिडियो YouTube मा हेर्नुहोस्", "url": yt_url}],
          [{
              "text": "📲 साथीहरूलाई Share गर्नुहोस्",
              "url": f"https://t.me{yt_url}&text={title}",
          }],
      ]
  })
  teaser = create_telegram_teaser(video_path) if video_path else None
  chat_list = [
      cid.strip() for cid in TELEGRAM_CHAT_IDS.split(",") if cid.strip()
  ]

  for chat_id in chat_list:
    if teaser and os.path.exists(teaser):
      with open(teaser, "rb") as vid_file:
        requests.post(
            f"https://telegram.org{TELEGRAM_BOT_TOKEN}/sendVideo",
            data={
                "chat_id": chat_id,
                "caption": caption,
                "parse_mode": "Markdown",
                "reply_markup": reply_markup,
            },
            files={"video": vid_file},
        )
    else:
      requests.post(
          f"https://telegram.org{TELEGRAM_BOT_TOKEN}/sendMessage",
          json={
              "chat_id": chat_id,
              "text": caption,
              "parse_mode": "Markdown",
              "reply_markup": json.loads(reply_markup),
          },
      )
  print(f"🚀 {len(chat_list)} वटा Telegram ग्रुप/च्यानलमा बुस्ट गरियो!")


def generate_seo(trends="", is_boost=False, old_title=""):
  prompt = f"""
    तिमी एक YouTube Viral Growth Expert हौ। नयाँ च्यानलको भिडियोलाई Nepal र India दुवै देशमा भाइरल बनाउनु छ।
    आजको Trending Topics: {trends}
    {'यो भिडियोमा भ्युज कम आयो, तुरुन्तै अझ आक्रामक सस्पेन्स टाइटल देऊ। पुरानो टाइटल: ' + old_title if is_boost else ''}
    JSON मात्र देऊ:
    {{"title": "Hinglish + Nepali सस्पेन्स टाइटल (६० अक्षर भित्र) #shorts #viral", "description": "विवरण #Nepal #India #Viral #Trending", "tags": ["nepali viral video", "indian viral video", "shorts", "trending today", "viral"]}}
    """
  res = client.models.generate_content(
      model="gemini-3.5-flash-lite", contents=prompt
  )
  return json.loads(res.text.replace("```json", "").replace("```", "").strip())


def upload_test():
  if not os.path.exists("IMG_6468.mov"):
    print("❌ GitHub मा IMG_6468.mov भेटिएन ब्रो!")
    return
  youtube = get_youtube()
  trends = get_live_trends()
  seo = generate_seo(trends)
  body = {
      "snippet": {
          "title": seo["title"],
          "description": seo["description"],
          "tags": seo["tags"],
          "categoryId": "22",
          "defaultLanguage": "en",
          "defaultAudioLanguage": "hi",
      },
      "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
  }
  print("🚀 YouTube मा अपलोड हुँदैछ...")
  res = (
      youtube.videos()
      .insert(
          part="snippet,status",
          body=body,
          media_body=MediaFileUpload("IMG_6468.mov"),
      )
      .execute()
  )
  vid_id = res["id"]
  print(f"✅ अपलोड भयो! https://youtube.com{vid_id}")
  boost_on_telegram(vid_id, seo["title"], video_path="IMG_6468.mov")


def hourly_check():
  youtube = get_youtube()
  channels = youtube.channels().list(mine=True, part="contentDetails").execute()
  uploads_id = channels["items"][0]["contentDetails"]["relatedPlaylists"][
      "uploads"
  ]
  videos = (
      youtube.playlistItems()
      .list(playlistId=uploads_id, part="snippet", maxResults=3)
      .execute()
      .get("items", [])
  )
  trends = get_live_trends()

  for item in videos:
    vid_id = item["snippet"]["resourceId"]["videoId"]
    stats = (
        youtube.videos()
        .list(id=vid_id, part="statistics,snippet")
        .execute()["items"][0]
    )
    views = int(stats["statistics"].get("viewCount", 0))
    old_title = stats["snippet"]["title"]
    print(f"🔍 चेक: {old_title} | Views: {views}")

    if views < 1000:
      seo = generate_seo(trends, is_boost=True, old_title=old_title)
      snippet = stats["snippet"]
      snippet["title"], snippet["description"], snippet["tags"] = (
          seo["title"],
          seo["description"],
          seo["tags"],
      )
      youtube.videos().update(
          part="snippet", body={"id": vid_id, "snippet": snippet}
      ).execute()
      print(f"⚡ Auto-Boost! नयाँ टाइटल: {seo['title']}")
      boost_on_telegram(vid_id, seo["title"])

    try:
      comments = (
          youtube.commentThreads()
          .list(part="snippet", videoId=vid_id, maxResults=5)
          .execute()
          .get("items", [])
      )
      for c in comments:
        if c["snippet"]["totalReplyCount"] == 0:
          cid = c["id"]
          ctext = c["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
          reply = client.models.generate_content(
              model="gemini-3.5-flash-lite",
              contents=(
                  "युट्युबको यो कमेन्टलाई रमाइलो Hinglish/Nepali मा छोटो रिप्लाई"
                  f" देऊ: '{ctext}'"
              ),
          ).text.strip()
          youtube.comments().insert(
              part="snippet",
              body={"snippet": {"parentId": cid, "textOriginal": reply}},
          ).execute()
    except:
      pass


if __name__ == "__main__":
  if len(sys.argv) > 1 and sys.argv[1] == "upload":
    upload_test()
  else:
    hourly_check()
