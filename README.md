# Python 冒泡排序算法实现

本仓库提供了完整的冒泡排序算法实现，包含基础版本和多个优化版本。

## 文件说明

1. **bubble_sort.py** - 完整的冒泡排序实现，包含：
   - 基础冒泡排序
   - 优化版冒泡排序（添加标志位）
   - 进一步优化的冒泡排序（记录最后交换位置）
   - 降序排列版本
   - 完整的测试用例
   - 使用示例

2. **simple_bubble_sort.py** - 简洁版实现，适合快速使用

## 算法实现

### 基础冒泡排序
```python
def bubble_sort(arr):
    n = len(arr)
    for i in range(n):
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
    return arr
```

### 优化版冒泡排序
```python
def bubble_sort_optimized(arr):
    n = len(arr)
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swapped = True
        if not swapped:
            break
    return arr
```

## 使用示例

### 基础使用
```python
from bubble_sort import bubble_sort

data = [64, 34, 25, 12, 22, 11, 90]
sorted_data = bubble_sort(data.copy())
print(sorted_data)  # 输出: [11, 12, 22, 25, 34, 64, 90]
```

### 使用优化版本
```python
from bubble_sort import bubble_sort_optimized

data = [64, 34, 25, 12, 22, 11, 90]
sorted_data = bubble_sort_optimized(data.copy())
print(sorted_data)  # 输出: [11, 12, 22, 25, 34, 64, 90]
```

### 降序排列
```python
from bubble_sort import bubble_sort_descending

data = [64, 34, 25, 12, 22, 11, 90]
sorted_data = bubble_sort_descending(data.copy())
print(sorted_data)  # 输出: [90, 64, 34, 25, 22, 12, 11]
```

## 运行测试

运行完整测试：
```bash
python bubble_sort.py
```

运行简洁版示例：
```bash
python simple_bubble_sort.py
```

## 算法特性

- **时间复杂度**:
  - 最坏情况: O(n²)
  - 平均情况: O(n²)
  - 最好情况（优化版）: O(n) - 当数组已经排序时

- **空间复杂度**: O(1) - 原地排序

- **稳定性**: 稳定排序算法（相同元素的相对位置不变）

- **适用场景**:
  - 小规模数据排序
  - 教学演示
  - 需要稳定排序且数据量不大的情况

## 优化点说明

1. **标志位优化**: 添加 `swapped` 标志，如果某一轮没有发生交换，说明数组已经排序完成，可以提前结束。

2. **记录最后交换位置**: 记录最后一次交换的位置，下一轮只需要比较到这个位置即可。

3. **鸡尾酒排序（双向冒泡）**: 可以进一步优化为从左到右和从右到左交替进行（本实现未包含）。

## 注意事项

1. 冒泡排序是原地排序算法，会修改原始数组。如果需要保留原数组，请使用 `arr.copy()`。

2. 对于大规模数据，建议使用更高效的排序算法（如快速排序、归并排序等）。

3. 本实现支持整数、浮点数等可比较的数据类型。