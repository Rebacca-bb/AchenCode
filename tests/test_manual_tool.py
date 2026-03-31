"""
简单的测试框架验证模块

这个模块包含基本的测试函数，用于验证 pytest 测试框架是否正常工作。
"""


def test_basic_assertion():
    """测试基本的断言功能"""
    # 测试相等的断言
    assert 1 + 1 == 2
    
    # 测试布尔值的断言
    assert True is True
    
    # 测试字符串的断言
    assert "hello" == "hello"


def test_list_operations():
    """测试列表操作的断言"""
    # 测试列表长度
    test_list = [1, 2, 3]
    assert len(test_list) == 3
    
    # 测试列表包含元素
    assert 2 in test_list
    
    # 测试列表索引
    assert test_list[0] == 1


def test_string_operations():
    """测试字符串操作的断言"""
    # 测试字符串拼接
    assert "hello" + " " + "world" == "hello world"
    
    # 测试字符串长度
    assert len("test") == 4
    
    # 测试字符串大小写转换
    assert "HELLO".lower() == "hello"
