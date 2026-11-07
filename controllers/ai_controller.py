from services.ai_service import process_youtube_video, process_text


def generate_categories_controller(video_id=None, content=None):

    if video_id:
        return process_youtube_video(video_id)

    return process_text(content)