"""自定义异常类"""

class HelloAgentsException(Exception):
    """基础异常"""
    pass

class LLMException(HelloAgentsException):
    """LLM 调用异常"""
    pass

class ConfigException(HelloAgentsException):
    """配置异常"""
    pass

class ToolException(HelloAgentsException):
    """工具异常"""
    pass

class AgentException(HelloAgentsException):
    """代理异常"""
    pass
