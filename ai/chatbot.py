import os
import requests
import json
from config import SOLAR_PRO2_API_KEY

def get_solar_pro2_response(messages: list, context_data: str = None) -> str:
    """
    SOLAR Pro2 API를 호출하여 응답을 반환합니다.
    """
    if not SOLAR_PRO2_API_KEY:
        return "⚠️ SOLAR_PRO2_API_KEY 환경 변수가 설정되지 않았습니다."

    api_url = "https://api.upstage.ai/v1/solar/chat/completions" # 가정된 엔드포인트
    headers = {
        "Authorization": f"Bearer {SOLAR_PRO2_API_KEY}",
        "Content-Type": "application/json"
    }
    
    # Context System Prompt Injection
    system_prompt = "당신은 'Electricity Bill Master' 시스템의 전문 전력비 분석 AI 어시스턴트입니다. 사용자가 제공하는 전력비 데이터를 바탕으로 질문에 정확하고 전문적으로 답변해야 합니다."
    if context_data:
        system_prompt += f"\n\n[현재 조회 중인 전력비 데이터 컨텍스트]\n{context_data}\n\n위 데이터를 참고하여 사용자의 질문에 답변하세요."

    # Copy and prepend system message
    req_messages = [{"role": "system", "content": system_prompt}] + messages

    payload = {
        "model": "solar-1-mini-chat", # 또는 "solar-pro2" 등 실제 지원하는 모델명
        "messages": req_messages,
        "temperature": 0.3
    }
    
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"]
        else:
            return "API 응답에서 결과를 찾을 수 없습니다."
            
    except requests.exceptions.RequestException as e:
        return f"🚨 API 통신 중 오류 발생: {str(e)}"
    except Exception as e:
        return f"🚨 내부 처리 오류: {str(e)}"
