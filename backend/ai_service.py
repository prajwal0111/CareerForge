import os
import json

from pathlib import Path

from dotenv import load_dotenv

from urllib.request import Request, urlopen

from urllib.error import HTTPError, URLError


# Load environment variables

load_dotenv(
    Path(__file__).with_name(".env")
)


API_URL = "https://api.openai.com/v1/responses"


# Generate AI response

def generate_ai_response(instructions, prompt):

    api_key = os.environ.get("OPENAI_API_KEY")

    model = os.environ.get(
        "OPENAI_MODEL",
        "gpt-5.4-mini"
    )


    if not api_key:

        raise RuntimeError(
            "OpenAI API key is missing"
        )


    # Prepare request data

    payload = {

        "model": model,

        "instructions": instructions,

        "input": prompt,

        "max_output_tokens": 600,

        "store": False

    }


    # Convert Python dictionary into JSON

    request_data = json.dumps(payload).encode("utf-8")


    # Create HTTP request

    request = Request(

        API_URL,

        data=request_data,

        headers={

            "Authorization": f"Bearer {api_key}",

            "Content-Type": "application/json"

        },

        method="POST"

    )


    try:

        with urlopen(request, timeout=60) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )


    except HTTPError as error:

        raise RuntimeError(
            f"AI API request failed: {error.code}"
        ) from None


    except (URLError, TimeoutError):

        raise RuntimeError(
            "Unable to connect to AI service"
        ) from None


    if result.get("status") != "completed":

        raise RuntimeError(
            "AI response was not completed"
        )


    # Extract generated text

    output_text = []


    for item in result.get("output", []):

        if item.get("type") == "message":

            for content in item.get("content", []):

                if content.get("type") == "output_text":

                    output_text.append(
                        content["text"]
                    )


    if not output_text:

        raise RuntimeError(
            "No AI-generated text was returned"
        )


    return "\n".join(output_text)


# Test AI service

if __name__ == "__main__":

    instructions = """
    You are a career mentor for college students.
    Explain concepts in simple English.
    """


    prompt = """
    Suggest five important technical skills
    for a beginner interested in becoming
    an AI Engineer.
    Explain each skill briefly.
    """


    result = generate_ai_response(
        instructions,
        prompt
    )


    print("\n===== AI CAREER GUIDANCE =====\n")

    print(result)