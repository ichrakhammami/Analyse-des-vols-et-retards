import os
from pymongo import MongoClient
DATABASE_NAME = "g2_team3_projet_finale"
FLIGHT_KEY = [
 "date",
 "airline",
 "flight_number",
 "origin",
 "destination",
 "scheduled_departure",
]
EVALUABLE = {
    "$and": [
        {"$eq": ["$cancelled", False]},
        {"$eq": ["$diverted", False]},
        {"$isNumber": "$arrival_delay"},
    ]
}
LATE = {"$and": [EVALUABLE, {"$gte": ["$arrival_delay", 15]}]}

def connect():
 uri = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27017/")
 return MongoClient(uri, serverSelectionTimeoutMS=4000)
def ensure_indexes(db):
 db.flights.create_index([(field, 1) for field in FLIGHT_KEY], unique=True)
 db.flights.create_index([("airline", 1), ("date", 1)])
 db.flights.create_index([("origin", 1), ("date", 1)])

def aggregate_delays(collection, filters, group):
    return list(collection.aggregate([
        {"$match": filters},
        {"$group": {
            "_id": group,
            "total": {"$sum": 1},
            "evaluable": {"$sum": {"$cond": [EVALUABLE, 1, 0]}},
            "late": {"$sum": {"$cond": [LATE, 1, 0]}},
        }},
        {"$set": {"rate": {"$cond": [
            {"$gt": ["$evaluable", 0]},
            {"$multiply": [{"$divide": ["$late", "$evaluable"]}, 100]},
            None,
        ]}}},
        {"$sort": {"_id": 1}},
    ]))
