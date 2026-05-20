#!/usr/bin/env python3
"""
Unified API client supporting both SURF Willma and UVA infrastructure.

Provides a single interface for making vision-language API calls that works
with either provider based on configuration.
"""

import base64
import logging
import os
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Union

import requests
from dotenv import load_dotenv
from openai import AsyncOpenAI
from PIL import Image

logger = logging.getLogger(__name__)


class UnifiedAPIClient:
    """
    Unified client for SURF Willma and UVA APIs.

    Supports both synchronous and asynchronous calls, automatically handling
    provider-specific authentication and request formatting.
    """

    # Provider configurations
    PROVIDERS = {
        "surf": {
            "base_url": "https://willma.surf.nl/api/v0",
            "auth_header": "X-API-KEY",
            "default_model": "Qwen 2.5 VL 32B Instruct AWQ",
            "vision_capable": True,
        },
        "uva": {
            "base_url": "https://ai-research-proxy.azurewebsites.net/",
            "auth_header": "Authorization",  # Uses OpenAI format
            "default_model": "gpt-4o-mini",
            "vision_capable": True,
        }
    }

    def __init__(
        self,
        provider: str = None,
        api_key: str = None,
        model: str = None,
    ):
        """
        Initialize unified API client.

        Args:
            provider: "surf" or "uva" (defaults to DEFAULT_PROVIDER env var or "surf")
            api_key: API key (defaults to SURF_API_KEY or UVA_API_KEY env var)
            model: Model name (defaults to provider's default model)
        """
        load_dotenv()

        # Determine provider
        self.provider = provider or os.getenv("DEFAULT_PROVIDER", "surf")
        if self.provider not in self.PROVIDERS:
            raise ValueError(f"Invalid provider: {self.provider}. Must be 'surf' or 'uva'")

        self.provider_config = self.PROVIDERS[self.provider]

        # Get API key
        if api_key:
            self.api_key = api_key
        elif self.provider == "surf":
            self.api_key = os.getenv("SURF_API_KEY")
        else:  # uva
            self.api_key = os.getenv("UVA_API_KEY")

        if not self.api_key:
            raise ValueError(f"API key not found for provider '{self.provider}'")

        # Set model
        self.model = model or self.provider_config["default_model"]

        # Initialize OpenAI client for UVA (uses AsyncOpenAI interface)
        if self.provider == "uva":
            self.openai_client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.provider_config["base_url"]
            )
        else:
            self.openai_client = None

        logger.info(f"Initialized UnifiedAPIClient: provider={self.provider}, model={self.model}")

    def _encode_image_to_base64(self, image: Union[str, Path, Image.Image]) -> str:
        """
        Encode image to base64 string.

        Args:
            image: File path, Path object, or PIL Image

        Returns:
            Base64 encoded string
        """
        if isinstance(image, (str, Path)):
            with open(image, 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8')
        elif isinstance(image, Image.Image):
            buffer = BytesIO()
            image.save(buffer, format='JPEG', quality=90)
            return base64.b64encode(buffer.getvalue()).decode('utf-8')
        else:
            raise TypeError(f"Unsupported image type: {type(image)}")

    async def chat_completion(
        self,
        messages: List[Dict],
        max_tokens: int = 4096,
        temperature: float = 0.0,
        **kwargs
    ) -> Dict:
        """
        Make a chat completion request (async).

        Args:
            messages: List of message dicts with role and content
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            **kwargs: Additional provider-specific parameters

        Returns:
            Response dict with provider-normalized format
        """
        if self.provider == "surf":
            return await self._surf_chat_completion(messages, max_tokens, temperature, **kwargs)
        else:  # uva
            return await self._uva_chat_completion(messages, max_tokens, temperature, **kwargs)

    async def _surf_chat_completion(
        self,
        messages: List[Dict],
        max_tokens: int,
        temperature: float,
        **kwargs
    ) -> Dict:
        """SURF Willma API call."""
        headers = {
            self.provider_config["auth_header"]: self.api_key,
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            **kwargs
        }

        # Use requests in async context (for now - can switch to httpx later)
        import asyncio
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: requests.post(
                f"{self.provider_config['base_url']}/chat/completions",
                headers=headers,
                json=payload,
                timeout=120
            )
        )

        if response.status_code != 200:
            raise Exception(f"SURF API error: {response.status_code} - {response.text[:500]}")

        return response.json()

    async def _uva_chat_completion(
        self,
        messages: List[Dict],
        max_tokens: int,
        temperature: float,
        **kwargs
    ) -> Dict:
        """UVA OpenAI-compatible API call."""
        response = await self.openai_client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs
        )

        # Convert to dict format matching SURF response
        return {
            "id": response.id,
            "created": response.created,
            "model": response.model,
            "choices": [
                {
                    "index": choice.index,
                    "message": {
                        "role": choice.message.role,
                        "content": choice.message.content
                    },
                    "finish_reason": choice.finish_reason
                }
                for choice in response.choices
            ],
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            }
        }

    async def extract_from_image(
        self,
        image: Union[str, Path, Image.Image],
        prompt: str,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Extract text/data from an image using vision-language model.

        Args:
            image: Image file path or PIL Image
            prompt: User prompt describing what to extract
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            system_prompt: Optional system prompt (prepended to user prompt)

        Returns:
            Model's text response
        """
        # Encode image
        image_base64 = self._encode_image_to_base64(image)

        # Build full prompt
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"

        # Construct messages
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": full_prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    }
                ]
            }
        ]

        # Make request
        response = await self.chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature
        )

        # Extract content
        return response["choices"][0]["message"]["content"]

    def get_model_info(self) -> Dict:
        """Get information about current model and provider."""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.provider_config["base_url"],
            "vision_capable": self.provider_config["vision_capable"]
        }


# Convenience function for backward compatibility
def create_client(provider: str = None, model: str = None) -> UnifiedAPIClient:
    """
    Create a unified API client.

    Args:
        provider: "surf" or "uva" (defaults to env var)
        model: Model name (defaults to provider default)

    Returns:
        UnifiedAPIClient instance
    """
    return UnifiedAPIClient(provider=provider, model=model)
