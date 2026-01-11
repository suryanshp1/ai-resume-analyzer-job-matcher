"""Fallback response handler for circuit breaker open states.

This module provides fallback responses when services are unavailable,
using cached responses or default values to enable graceful degradation.
"""

import json
import hashlib
from typing import Any, Dict, Optional
import redis.asyncio as redis


class FallbackHandler:
    """Handles fallback responses for circuit breaker open states.
    
    When a circuit breaker is open (service unavailable), this handler
    provides fallback responses using:
    1. Cached successful responses from previous calls
    2. Default responses for common operations
    3. Error responses with appropriate status information
    """
    
    def __init__(self, cache: Optional[redis.Redis] = None):
        """Initialize fallback handler with optional cache.
        
        Args:
            cache: Optional Redis client for caching responses.
                   If not provided, only default fallbacks will be available.
        """
        self.cache = cache
        self._default_ttl = 300  # 5 minutes default TTL
    
    def _generate_cache_key(
        self,
        service_name: str,
        operation: str,
        request_data: Dict
    ) -> str:
        """Generate a cache key for a service operation.
        
        Creates a deterministic cache key based on service, operation,
        and request parameters.
        
        Args:
            service_name: Name of the service
            operation: Operation/method name
            request_data: Request parameters as dictionary
        
        Returns:
            Cache key string
        """
        # Create a deterministic string representation
        request_str = json.dumps(request_data, sort_keys=True)
        request_hash = hashlib.md5(request_str.encode()).hexdigest()
        
        return f"fallback:{service_name}:{operation}:{request_hash}"
    
    async def get_fallback_response(
        self,
        service_name: str,
        operation: str,
        request_data: Dict
    ) -> Dict:
        """Get fallback response for a failed operation.
        
        Attempts to retrieve a cached response first, then falls back
        to default responses if no cache is available.
        
        Args:
            service_name: Name of the service that failed
            operation: Operation/method that was attempted
            request_data: Request parameters
        
        Returns:
            Fallback response dictionary
        """
        # Try to get cached response
        if self.cache is not None:
            cached_response = await self._get_cached_response(
                service_name,
                operation,
                request_data
            )
            if cached_response is not None:
                return cached_response
        
        # Fall back to default response
        return self._get_default_response(service_name, operation)
    
    async def _get_cached_response(
        self,
        service_name: str,
        operation: str,
        request_data: Dict
    ) -> Optional[Dict]:
        """Retrieve cached response from Redis.
        
        Args:
            service_name: Name of the service
            operation: Operation name
            request_data: Request parameters
        
        Returns:
            Cached response dictionary or None if not found
        """
        if self.cache is None:
            return None
        
        try:
            cache_key = self._generate_cache_key(service_name, operation, request_data)
            cached_data = await self.cache.get(cache_key)
            
            if cached_data:
                return json.loads(cached_data)
            
        except Exception as e:
            # Log error but don't fail - fall back to default
            print(f"Error retrieving cached response: {e}")
        
        return None
    
    def _get_default_response(
        self,
        service_name: str,
        operation: str
    ) -> Dict:
        """Get default fallback response.
        
        Provides a safe default response when no cached data is available.
        
        Args:
            service_name: Name of the service
            operation: Operation name
        
        Returns:
            Default fallback response dictionary
        """
        return {
            "status": "unavailable",
            "message": f"Service {service_name} is temporarily unavailable",
            "operation": operation,
            "fallback": True,
            "data": None
        }
    
    async def cache_successful_response(
        self,
        service_name: str,
        operation: str,
        request_data: Dict,
        response: Any,
        ttl: Optional[int] = None
    ) -> None:
        """Cache successful response for fallback use.
        
        Stores successful responses in Redis for use as fallbacks
        when the service becomes unavailable.
        
        Args:
            service_name: Name of the service
            operation: Operation name
            request_data: Request parameters
            response: Successful response to cache
            ttl: Time-to-live in seconds (uses default if not provided)
        """
        if self.cache is None:
            return
        
        try:
            cache_key = self._generate_cache_key(service_name, operation, request_data)
            
            # Convert response to dictionary if needed
            # Check if it's a protobuf message
            try:
                from google.protobuf.json_format import MessageToDict
                from google.protobuf.message import Message
                
                if isinstance(response, Message):
                    response_data = MessageToDict(response, preserving_proto_field_name=True)
                elif hasattr(response, 'to_dict'):
                    response_data = response.to_dict()
                elif isinstance(response, dict):
                    response_data = response
                else:
                    response_data = {"data": str(response)}
            except ImportError:
                # Fallback if protobuf not available
                if hasattr(response, 'to_dict'):
                    response_data = response.to_dict()
                elif isinstance(response, dict):
                    response_data = response
                else:
                    response_data = {"data": str(response)}
            
            # Add metadata
            cached_response = {
                "response": response_data,
                "cached_at": None,  # Could add timestamp if needed
                "service": service_name,
                "operation": operation
            }
            
            # Store in Redis with TTL
            ttl = ttl or self._default_ttl
            await self.cache.setex(
                cache_key,
                ttl,
                json.dumps(cached_response)
            )
            
        except Exception as e:
            # Log error but don't fail the main operation
            print(f"Error caching response: {e}")
    
    async def clear_cache_for_service(self, service_name: str) -> None:
        """Clear all cached responses for a service.
        
        Useful when a service is updated or when cache should be invalidated.
        
        Args:
            service_name: Name of the service to clear cache for
        """
        if self.cache is None:
            return
        
        try:
            # Find all keys for this service
            pattern = f"fallback:{service_name}:*"
            
            # Scan and delete matching keys
            cursor = 0
            while True:
                cursor, keys = await self.cache.scan(cursor, match=pattern, count=100)
                if keys:
                    await self.cache.delete(*keys)
                if cursor == 0:
                    break
                    
        except Exception as e:
            print(f"Error clearing cache for service {service_name}: {e}")
    
    async def get_cache_stats(self, service_name: str) -> Dict[str, int]:
        """Get cache statistics for a service.
        
        Args:
            service_name: Name of the service
        
        Returns:
            Dictionary with cache statistics
        """
        if self.cache is None:
            return {"cached_responses": 0}
        
        try:
            pattern = f"fallback:{service_name}:*"
            cursor = 0
            count = 0
            
            while True:
                cursor, keys = await self.cache.scan(cursor, match=pattern, count=100)
                count += len(keys)
                if cursor == 0:
                    break
            
            return {"cached_responses": count}
            
        except Exception as e:
            print(f"Error getting cache stats: {e}")
            return {"cached_responses": 0}
