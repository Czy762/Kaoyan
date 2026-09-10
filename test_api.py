"""Test DashScope API with base64 image"""
import base64
import httpx
import asyncio
import os
import sys

async def test_api():
    # Read image
    image_path = r"D:\膳食\ShanShiRE\RAG-ShanShi-starter（re）\upload_637e28b1-199e-4eaa-9ed7-b7071423ae46.jpg"
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")
    
    print(f"Image size: {len(image_data)} chars")
    
    # Test API
    api_key = "sk-ws-H.EERXRXI.m7S0.MEYCIQDEeCAhFe2KCo8oOlMDCTmmyZNETiGfHv3LeMifJq5CrAIhAKHRKCPWOtiz1GyWhd_nrmEJ9uT7rzLDuk0pC56l0pIc"
    base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    
    async with httpx.AsyncClient(timeout=60) as client:
        # Test text-only
        print("\n=== Testing text-only ===")
        r = await client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "qwen3-omni-flash",
                "messages": [{"role": "user", "content": "你好"}],
                "max_tokens": 10
            }
        )
        print(f"Status: {r.status_code}")
        print(f"Response: {r.text[:200]}")
        
        # Test with base64 image
        print("\n=== Testing with base64 image ===")
        r = await client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "qwen3-omni-flash",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "这是什么食物"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}}
                    ]
                }],
                "max_tokens": 50
            }
        )
        print(f"Status: {r.status_code}")
        print(f"Response: {r.text[:500]}")

if __name__ == "__main__":
    asyncio.run(test_api())
