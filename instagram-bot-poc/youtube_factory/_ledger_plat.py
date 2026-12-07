from topics import record_post
record_post("animal", "The Platypus Is a Mammal That Lays Eggs and Has Venom Spurs",
            "PKhlLCZ45n4", "Fact Shorts", "short", key_suffix="::short")
import json
print(json.load(open("posted_topics.json", encoding="utf-8"))["posted"]["the platypus is a mammal that lays eggs and has venom spurs::short"])
