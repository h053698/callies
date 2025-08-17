import io
import os
import uuid
import hashlib
from pathlib import Path

from aiohttp import ClientSession
from fastapi import FastAPI, HTTPException
from starlette.responses import StreamingResponse, FileResponse
import uvicorn

app = FastAPI()

# 캐시 디렉토리 설정
CACHE_DIR = Path("voice_cache")
CACHE_DIR.mkdir(exist_ok=True)

# 메모리 캐시 (name -> uuid 매핑)
name_to_uuid = {}

def get_cache_key(name: str) -> str:
    """이름을 기반으로 캐시 키 생성"""
    return hashlib.md5(name.encode()).hexdigest()

@app.get("/voice/direct-tts/{name}")
async def direct_tts(name: str):
    """TTS 음성 생성 및 캐싱"""
    cache_key = get_cache_key(name)
    
    # 이미 캐시된 경우 UUID 반환
    if cache_key in name_to_uuid:
        return {"uuid": name_to_uuid[cache_key]}
    
    voice_id = "H8ObVvroE5JXeeUSJakg"
    
    # ElevenLabs API 호출
    async with ClientSession(
        "https://api.elevenlabs.io/v1/",
        headers={
            "xi-api-key": ""
        }
    ) as session:
        print(f"Generating TTS for: {name}")
        voice_response = await session.post(
            f"text-to-speech/{voice_id}",
            json={
                "text": f"{name}님.",
                "model_id": "eleven_multilingual_v2"
            }
        )
        
        if voice_response.status != 200:
            raise HTTPException(status_code=500, detail="TTS 생성 실패")
            
        audio_data = await voice_response.read()
        
        # UUID 생성 및 파일 저장
        file_uuid = str(uuid.uuid4())
        file_path = CACHE_DIR / f"{file_uuid}.mp3"
        
        with open(file_path, "wb") as f:
            f.write(audio_data)
        
        # 메모리 캐시에 저장
        name_to_uuid[cache_key] = file_uuid
        
        print(f"Cached voice file: {file_uuid}")
        return {"uuid": file_uuid}

@app.get("/voice/file/{file_uuid}")
async def get_voice_file(file_uuid: str):
    """UUID를 통해 음성 파일 반환"""
    file_path = CACHE_DIR / f"{file_uuid}.mp3"
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="음성 파일을 찾을 수 없습니다")

    with open(file_path, "rb") as f:
        audio_data = f.read()
    
    return StreamingResponse(
        io.BytesIO(audio_data),
        media_type="audio/mpeg",
        headers={"Content-Disposition": f"inline; filename={file_uuid}.mp3"}
    )

@app.delete("/voice/cache/{file_uuid}")
async def delete_cached_file(file_uuid: str):
    """캐시된 파일 삭제"""
    file_path = CACHE_DIR / f"{file_uuid}.mp3"
    
    if file_path.exists():
        os.remove(file_path)
        # 메모리 캐시에서도 제거
        for key, value in list(name_to_uuid.items()):
            if value == file_uuid:
                del name_to_uuid[key]
                break
        return {"message": "파일이 삭제되었습니다"}
    else:
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다")

@app.get("/voice/cache/list")
async def list_cached_files():
    """캐시된 파일 목록 조회"""
    cached_files = []
    for file_path in CACHE_DIR.glob("*.mp3"):
        file_uuid = file_path.stem
        cached_files.append({
            "uuid": file_uuid,
            "file_size": file_path.stat().st_size,
            "created": file_path.stat().st_mtime
        })
    return {"cached_files": cached_files}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)