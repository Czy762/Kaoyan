"""Test DashScope API with base64 image"""
import base64
import httpx
import asyncio

async def test():
    with open('/app/test.jpg', 'rb') as f:
        data = base64.b64encode(f.read()).decode()
    
    print(f'Base64 length: {len(data)}')
    
    api_key = 'sk-ws-H.EERXRXI.m7S0.MEYCIQDEeCAhFe2KCo8oOlMDCTmmyZNETiGfHv3LeMifJq5CrAIhAKHRKCPWOtiz1GyWhd_nrmEJ9uT7rzLDuk0pC56l0pIc'
    base_url = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f'{base_url}/chat/completions',
            headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
            json={
                'model': 'qwen3-omni-flash',
                'messages': [{
                    'role': 'user',
                    'content': [
                        {'type': 'text', 'text': '这是什么食物'},
                        {'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{data}'}}
                    ]
                }],
                'max_tokens': 50
            }
        )
        print(f'Status: {r.status_code}')
        print(f'Response: {r.text[:500]}')

if __name__ == '__main__':
    asyncio.run(test())
