from database.db import db
from bson import ObjectId


def create_post_view(user_id, post_id):
    return db.post_views.update_one(
        {
            "user_id": ObjectId(user_id),
            "post_id": ObjectId(post_id)
        },
        {
            "$setOnInsert": {
                "user_id": ObjectId(user_id),
                "post_id": ObjectId(post_id)
            }
        },
        upsert=True
    )


def delete_post_view(user_id, post_id):
    return db.post_views.delete_one({
        "user_id": ObjectId(user_id),
        "post_id": ObjectId(post_id)
    })
    
def delete_all_user_views(user_id):
    return db.post_views.delete_many({
        "user_id": ObjectId(user_id)
    })