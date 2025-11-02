"""
Airflow Providers Configuration
Custom providers for MLOps integration with missing dependencies
"""

# Mock implementations for missing providers
from airflow.models.baseoperator import BaseOperator
from airflow.sensors.base_sensor_operator import BaseSensorOperator
from airflow.exceptions import AirflowException
from airflow.utils.decorators import apply_defaults
from typing import Dict, Any, Optional
import logging
import json
import time

logger = logging.getLogger(__name__)


class MockSlackAPIPostOperator(BaseOperator):
    """Mock Slack operator for environments where Slack provider is not available"""
    
    template_fields = ('channel', 'text', 'username', 'icon_emoji')
    
    @apply_defaults
    def __init__(
        self,
        channel: str,
        text: str,
        slack_conn_id: str = 'slack_default',
        username: str = 'Airflow',
        icon_emoji: str = ':airflow:',
        *args,
        **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.channel = channel
        self.text = text
        self.slack_conn_id = slack_conn_id
        self.username = username
        self.icon_emoji = icon_emoji
    
    def execute(self, context):
        """Mock Slack post - logs message instead"""
        message = f"""
SLACK MESSAGE:
Channel: {self.channel}
User: {self.username}
Text: {self.text}
Emoji: {self.icon_emoji}
Timestamp: {context['ds']}
        """.strip()
        
        logger.info(f"Mock Slack post to {self.channel}")
        logger.info(message)
        
        # In production, this would post to Slack
        return {"slack_post_id": f"mock_{int(time.time())}"}


class MockHttpOperator(BaseOperator):
    """Mock HTTP operator for environments where HTTP provider is not available"""
    
    template_fields = ('endpoint', 'method', 'data')
    
    @apply_defaults
    def __init__(
        self,
        endpoint: str,
        method: str = 'GET',
        data: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        http_conn_id: Optional[str] = None,
        *args,
        **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.endpoint = endpoint
        self.method = method.upper()
        self.data = data
        self.headers = headers or {}
        self.http_conn_id = http_conn_id
    
    def execute(self, context):
        """Mock HTTP request"""
        logger.info(f"Mock HTTP {self.method} to {self.endpoint}")
        logger.info(f"Headers: {self.headers}")
        if self.data:
            logger.info(f"Data: {self.data}")
        
        # In production, this would make actual HTTP request
        mock_response = {
            "status_code": 200,
            "response": {"message": "Mock HTTP request successful"},
            "headers": {"content-type": "application/json"}
        }
        
        return mock_response


class MockHttpSensor(BaseSensorOperator):
    """Mock HTTP sensor for environments where HTTP provider is not available"""
    
    @apply_defaults
    def __init__(
        self,
        endpoint: str,
        http_conn_id: Optional[str] = None,
        request_params: Optional[Dict[str, Any]] = None,
        response_check: Optional[callable] = None,
        *args,
        **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.endpoint = endpoint
        self.http_conn_id = http_conn_id
        self.request_params = request_params or {}
        self.response_check = response_check
    
    def poke(self, context):
        """Mock HTTP poke"""
        logger.info(f"Mock HTTP sensor poke to {self.endpoint}")
        logger.info(f"Request params: {self.request_params}")
        
        # Simulate HTTP response
        mock_response = {
            "status": "success",
            "data": {"message": "Mock HTTP response"}
        }
        
        # Apply response check if provided
        if self.response_check:
            return self.response_check(mock_response)
        
        # Default behavior: return True after first poke
        return True


class MockTriggerDagRunOperator(BaseOperator):
    """Mock DAG trigger operator for environments where trigger provider is not available"""
    
    template_fields = ('trigger_dag_id', 'conf')
    
    @apply_defaults
    def __init__(
        self,
        trigger_dag_id: str,
        conf: Optional[Dict[str, Any]] = None,
        wait_for_completion: bool = False,
        *args,
        **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.trigger_dag_id = trigger_dag_id
        self.conf = conf or {}
        self.wait_for_completion = wait_for_completion
    
    def execute(self, context):
        """Mock DAG trigger"""
        logger.info(f"Mock triggering DAG: {self.trigger_dag_id}")
        logger.info(f"Configuration: {self.conf}")
        logger.info(f"Wait for completion: {self.wait_for_completion}")
        
        # In production, this would trigger the actual DAG
        trigger_result = {
            "dag_run_id": f"mock_run_{int(time.time())}",
            "status": "triggered",
            "message": f"DAG {self.trigger_dag_id} triggered successfully"
        }
        
        return trigger_result


def mock_send_slack_notification(
    slack_conn_id: str = 'slack_default',
    text: str = '',
    channel: str = '#mlops-alerts',
    username: str = 'Airflow'
):
    """Mock Slack notification function"""
    def decorator(func):
        def wrapper(context):
            try:
                result = func(context)
                message = f"""
SLACK NOTIFICATION:
Channel: {channel}
User: {username}
Text: {text}
Timestamp: {context.get('ds', 'unknown')}
Function: {func.__name__}
Result: {result}
                """.strip()
                
                logger.info("Mock Slack notification sent:")
                logger.info(message)
                return result
            except Exception as e:
                error_msg = f"Failed to send Slack notification: {e}"
                logger.error(error_msg)
                raise AirflowException(error_msg)
        return wrapper
    return decorator


# Export mock providers
__all__ = [
    'MockSlackAPIPostOperator',
    'MockHttpOperator', 
    'MockHttpSensor',
    'MockTriggerDagRunOperator',
    'mock_send_slack_notification'
]


# Monkey patch to make these available as standard providers
try:
    from airflow.providers.slack.operators.slack import SlackAPIPostOperator
    from airflow.providers.http.operators.http import SimpleHttpOperator as HttpOperator
    from airflow.providers.http.sensors.http import HttpSensor
    from airflow.operators.trigger_dagrun import TriggerDagRunOperator
    from airflow.providers.slack.notifications.slack import send_slack_notification
    REAL_PROVIDERS = True
except ImportError:
    # Use mock providers
    SlackAPIPostOperator = MockSlackAPIPostOperator
    HttpOperator = MockHttpOperator
    HttpSensor = MockHttpSensor
    TriggerDagRunOperator = MockTriggerDagRunOperator
    send_slack_notification = mock_send_slack_notification
    REAL_PROVIDERS = False
    logger.warning("Using mock providers - real providers not available")

# Make them available at module level
__all__.extend([
    'SlackAPIPostOperator',
    'HttpOperator',
    'HttpSensor', 
    'TriggerDagRunOperator',
    'send_slack_notification',
    'REAL_PROVIDERS'
])