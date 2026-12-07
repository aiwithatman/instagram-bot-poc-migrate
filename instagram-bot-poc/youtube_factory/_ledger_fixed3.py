from topics import record_post

record_post("animal", "The Goblin Shark Has Teeth Like Glass and Cannot Stop Growing",
            "qB7kQ9TgcJM", "Fact Shorts", "short", key_suffix="::short")
record_post("history", "The Mary Celeste: A Crewless Ship Found Perfectly Afloat",
            "P1K7E7Q60RE", "Fact Shorts", "short", key_suffix="::short")
record_post("animal", "The Octopus Has Three Hearts and Nine Brains",
            "5cjEkmalnek", "Animal Facts", "1080")
import json
p = json.load(open("posted_topics.json", encoding="utf-8"))["posted"]
for k in ["the goblin shark has teeth like glass and cannot stop growing::short",
          "the mary celeste: a crewless ship found perfectly afloat::short",
          "the octopus has three hearts and nine brains"]:
    print(k, "->", p[k]["video_id"])
