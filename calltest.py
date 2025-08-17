import uuid

import jwt
from dotenv import load_dotenv
import os
import aiohttp
import asyncio
import time

load_dotenv()

VONAGE_APPLICATION_ID = os.environ.get("VONAGE_APPLICATION_ID")
OUTBOUND_NUMBER = os.environ["OUTBOUND_NUMBER"]

print(OUTBOUND_NUMBER)


def generate_jwt() -> str:
    """JWT 토큰 생성"""
    if not VONAGE_APPLICATION_ID:
        raise ValueError("VONAGE_APPLICATION_ID가 환경변수에 설정되어야 합니다")

    now = int(time.time())
    payload = {
        "application_id": VONAGE_APPLICATION_ID,
        "iat": now,
        "exp": now + 3600,  # 1시간
        "jti": str(uuid.uuid4()),
    }

    return jwt.encode(payload, open("./private.key").read(), algorithm="RS256")


class VonageService:
    def __init__(self):
        self.base_url = "https://api.nexmo.com"
        self.voice_url = "https://api.vonage.com"

    async def make_call(
        self, to_number: str, from_number: str, answer_url: str
    ) -> dict:
        """전화 걸기"""
        headers = {
            "Authorization": f"Bearer {generate_jwt()}",  # 매번 새로 생성
            "Content-Type": "application/json",
        }

        payload = {
            "to": [{"type": "phone", "number": to_number}],
            "from": {"type": "phone", "number": from_number},
            "answer_url": [answer_url],
            "answer_method": "GET",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.voice_url}/v1/calls", headers=headers, json=payload
            ) as response:
                result = await response.json()
                return {"status_code": response.status, "data": result}

    async def get_call_details(self, call_uuid: str) -> dict:
        """통화 상세 정보 조회"""
        headers = {"Authorization": f"Bearer {generate_jwt()}"}  # 매번 새로 생성

        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.voice_url}/v1/calls/{call_uuid}", headers=headers
            ) as response:
                result = await response.json()
                return {"status_code": response.status, "data": result}

    async def modify_call(self, call_uuid: str, action: str) -> dict:
        """통화 수정 (음소거, 음소거 해제, 통화 종료 등)"""
        headers = {
            "Authorization": f"Bearer {generate_jwt()}",  # 매번 새로 생성
            "Content-Type": "application/json",
        }

        payload = {"action": action}

        async with aiohttp.ClientSession() as session:
            async with session.put(
                f"{self.voice_url}/v1/calls/{call_uuid}", headers=headers, json=payload
            ) as response:
                result = await response.json()
                return {"status_code": response.status, "data": result}

    async def play_audio_to_call(self, call_uuid: str, stream_url: str) -> dict:
        """통화 중 오디오 재생"""
        headers = {
            "Authorization": f"Bearer {generate_jwt()}",  # 매번 새로 생성
            "Content-Type": "application/json",
        }

        payload = {"stream_url": [stream_url], "loop": 0}

        async with aiohttp.ClientSession() as session:
            async with session.put(
                f"{self.voice_url}/v1/calls/{call_uuid}/stream",
                headers=headers,
                json=payload,
            ) as response:
                result = await response.json()
                return {"status_code": response.status, "data": result}

    async def play_tts_to_call(
        self, call_uuid: str, text: str, language: str = "ko-KR"
    ) -> dict:
        """통화 중 TTS 재생"""
        headers = {
            "Authorization": f"Bearer {generate_jwt()}",  # 매번 새로 생성
            "Content-Type": "application/json",
        }

        payload = {"text": text, "language": language, "style": 0}

        async with aiohttp.ClientSession() as session:
            async with session.put(
                f"{self.voice_url}/v1/calls/{call_uuid}/talk",
                headers=headers,
                json=payload,
            ) as response:
                result = await response.json()
                return {"status_code": response.status, "data": result}


# Vonage 서비스 인스턴스
vonage = VonageService()

async def main():
    username = input("사용자 이름: ")
    INBOUND_NUMBER = input("수신 전화번호: ")

    headers = {
        "Authorization": f"Bearer {generate_jwt()}",  # 매번 새로 생성
        "Content-Type": "application/json",
    }
    async with aiohttp.ClientSession() as session:
        response = await session.get(
            f"https://merry-free-gibbon.ngrok-free.app/voice/direct-tts/{username}",
        )
        user_data = await response.json()
        if response.status != 200:
            print(f"사용자 조회 실패: {user_data}")
            return

    generated_tts_uuid = user_data.get("uuid")

    async with aiohttp.ClientSession() as session:
        test = await session.post("https://api.nexmo.com/v1/calls",
            headers=headers,
            json={
                "to": [{"type": "phone", "number": INBOUND_NUMBER}],
                "from": {"type": "phone", "number": OUTBOUND_NUMBER},
                "ncco": [
                    {
                        "action": "stream",
                        "streamUrl": ["https://callie-ai-voice.s3.thnos.app/kr/startup1.mp3"],
                        "level": 1,
                    },
                    {
                        "action": "stream",
                        "streamUrl": [f"https://merry-free-gibbon.ngrok-free.app/voice/file/{generated_tts_uuid}"],
                        "level": 1,
                    },
                    {
                        "action": "stream",
                        "streamUrl": ["https://callie-ai-voice.s3.thnos.app/kr/startup3.mp3"],
                        "level": 1,
                    },
                    {
                        "action": "stream",
                        "streamUrl": ["https://callie-ai-voice.s3.thnos.app/kr/startup4.mp3"],
                        "level": 1,
                    }
                ]
            })
        print(await test.json())

asyncio.run(main())