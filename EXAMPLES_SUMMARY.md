# YAML Configuration Examples - Summary

## 📚 已创建的文档和示例

### 1. **YAML_EXAMPLES.md** (19.5 KB - 完整参考文档)

全面的YAML配置指南，包含：

| 部分 | 内容 |
|------|------|
| **基础概念** | global配置、路径解析、输出管理 |
| **group_instances** | 2个详细示例（单/多wrapper） |
| **add_feedthrough** | 6个详细示例（stages=0/1/3等） |
| **常见模式** | 调试穿通、时钟域穿过、内部时钟 |
| **多层级设计** | 完整SoC示例 |
| **错误处理** | 4个常见错误 + 解决方案 |
| **最佳实践** | 命名规范、调试技巧 |

**主要覆盖场景：**
- ✅ 组合逻辑穿通 (stages=0)
- ✅ 单阶FF (stages=1)
- ✅ 多阶管道 (stages>1)
- ✅ 端口时钟/复位 (source: port)
- ✅ 内部信号时钟 (source: signal)
- ✅ 无复位配置
- ✅ 深层嵌套路径
- ✅ 多信号同时穿通

---

### 2. **examples/ 目录** (5个可运行的配置文件)

#### **ex1_basic_combinational.yaml** ⭐ 初级
```yaml
# 最简单的场景：8位信号从CPU穿过顶层到内存控制器
stages: 0  # 无延迟
# 修改文件：chip_top.sv, mem_controller.sv
```
**关键学习点：** 源端口验证、目标端口创建、assign穿通逻辑

---

#### **ex2_single_ff_stage.yaml** ⭐⭐ 中级
```yaml
# 单个FF同步化：8位数据在AXI接口处延迟1拍
stages: 1
clock: { name: clk, source: port }
reset: { name: rst_n, source: port, active_low: true }
```
**关键学习点：** 时钟配置、复位配置、always_ff生成、初始值

**生成的RTL：**
```verilog
always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n) begin
    signal_ff <= 1'b0;
  end else begin
    signal_ff <= signal_i;
  end
end
```

---

#### **ex3_internal_signals.yaml** ⭐⭐⭐ 高级
```yaml
# 使用模块内部信号作为时钟/复位
clock: { name: clk_fast, source: signal }  # 内部生成的时钟
reset: { name: grant_mask, source: signal } # 内部信号
```
**关键学习点：**
- source: port vs source: signal 的区别
- 内部信号验证机制
- 适用场景：PLL、时钟生成器等

---

#### **ex4_multi_signals.yaml** ⭐⭐ 中级
```yaml
# 3个独立的穿通信号
add_feedthrough:
  - port_name: instr_trace    # 32位，stages=0
  - port_name: exec_status    # 3位，stages=0
  - port_name: mem_valid      # 1位，stages=1
```
**关键学习点：**
- 单个配置文件多条信号
- 每条信号独立路径
- 同一模块被多次修改的处理

---

#### **ex5_group_instances.yaml** ⭐ 初级
```yaml
# 将两个DMA通道分组到wrapper中
wrapper_name: u_dma_channels
instances: [u_dma_ch0, u_dma_ch1]
```
**关键学习点：** wrapper生成、实例替换、信号分类

---

### 3. **examples/README.md** (9.7 KB - 使用指南)

快速参考文档：

| 部分 | 内容 |
|------|------|
| **快速开始** | 7个基础命令 |
| **示例说明** | 每个ex文件的详细描述 |
| **常见任务** | 调试端口、CDC、设计组织 |
| **调试技巧** | dry-run、verbose、分步执行 |
| **错误排查** | 4个常见问题和解决方案 |
| **快速参考** | 最小配置、完整参考 |
| **运行示例** | 逐个执行命令 |

---

## 🎯 配置文件对标指南

根据你的需求，选择对应的配置：

### 需求1：添加调试信号
→ **ex1_basic_combinational.yaml**
- stages=0（无延迟）
- 最简单的实现

### 需求2：同步跨时钟信号
→ **ex2_single_ff_stage.yaml**
- stages=1或stages=2
- 配置时钟和复位

### 需求3：使用PLL内部时钟
→ **ex3_internal_signals.yaml**
- source: signal（内部信号）
- 不修改端口列表

### 需求4：多条穿通信号
→ **ex4_multi_signals.yaml**
- 多个 add_feedthrough 条目
- 统一管理

### 需求5：组织大型设计
→ **ex5_group_instances.yaml**
- group_instances 操作
- 创建子系统wrapper

---

## 📖 学习路径

**推荐按照难度递进学习：**

```
初级 (⭐)
  ↓
  ex1: 组合逻辑穿通
  ex5: 实例分组

  ↓

中级 (⭐⭐)
  ↓
  ex2: 单FF穿通 + 时钟配置
  ex4: 多信号穿通

  ↓

高级 (⭐⭐⭐)
  ↓
  ex3: 内部信号作为时钟/复位
  YAML_EXAMPLES.md: 复杂设计
```

---

## 🚀 快速开始命令

### 预览示例（不修改文件）
```bash
cd rtl-edit
python -m rtl_modifier --config examples/ex1_basic_combinational.yaml --dry-run
```

### 运行示例（生成输出）
```bash
python -m rtl_modifier --config examples/ex2_single_ff_stage.yaml --verbose
```

### 查看输出
```bash
cat tests/rtl/out/example1/chip_top.sv
diff tests/rtl/src/chip_top.sv tests/rtl/out/example1/chip_top.sv
```

---

## 📋 YAML 配置对照表

### Global 配置
```yaml
global:
  input_dir: ./rtl/src          # RTL源文件目录
  output_dir: ./rtl/out         # 输出目录（null=原地修改）
  backup: true                  # 修改前备份
```

### add_feedthrough 核心字段

| 字段 | 类型 | 必需 | 说明 |
|-----|------|------|------|
| port_name | string | ✓ | 穿通信号基名 |
| width | int | ✓ | 位宽 |
| path | array | ✓ | 穿通路径（源→中间→目标） |
| instance | string | ✓ | 模块实例路径 |
| file | string | ✓ | 模块文件名 |
| port | string | ⚠️ | 源必需，目标可选 |
| role | enum | ✓ | source/destination/null |
| stages | int | - | 0=组合，1/2/3=FF级数 |
| clock.name | string | ⚠️ | stages>0时必需 |
| clock.source | enum | ⚠️ | port 或 signal |
| reset | object | - | 可选，stages>0时推荐 |

### group_instances 核心字段

| 字段 | 类型 | 说明 |
|-----|------|------|
| wrapper_name | string | 实例名（在parent中的名字） |
| wrapper_module | string | 模块名（定义） |
| wrapper_file | string | 输出文件名 |
| parent_file | string | 父模块文件 |
| instances | array | 要分组的实例列表 |

---

## ✨ 关键概念速查

### stages 参数
- **stages = 0**: `assign output = input;` (无延迟)
- **stages = 1**: 单个FF，生成 `always_ff`
- **stages = 2+**: 移位寄存器，生成管道

### clock/reset source
- **source: port**: 必须是模块的 input/output 端口
- **source: signal**: 必须是模块内声明的 logic/wire/reg

### role 参数
- **source**: 信号来源，port 必需
- **destination**: 信号目标，port 可选（默认=port_name_i）
- **null**: 中间穿过，两个端口都添加（port_name_i, port_name_o）

---

## 📚 完整文档导航

```
rtl-edit/
├── README.md                 # 主要文档 + 快速例子
├── YAML_EXAMPLES.md         # 详细参考 (19KB, 10+ 例子)
├── requirements.txt
├── examples/
│   ├── README.md            # 使用指南 (9KB)
│   ├── ex1_basic_combinational.yaml
│   ├── ex2_single_ff_stage.yaml
│   ├── ex3_internal_signals.yaml
│   ├── ex4_multi_signals.yaml
│   └── ex5_group_instances.yaml
├── tests/
│   ├── configs/             # 6个测试配置 (F1,F2,F5-7, G1-2, Y1-3)
│   └── run_tests.py
└── rtl_modifier/            # Python package
    ├── cli.py
    ├── config.py
    ├── feedthrough_gen.py
    ├── wrapper_gen.py
    └── ...
```

---

## 🎓 使用场景对应表

| 场景 | 推荐配置 | stages | clock | 文件数 |
|------|---------|--------|-------|--------|
| 添加调试端口 | ex1 | 0 | - | 2-3 |
| 同步单信号 | ex2 | 1 | port | 2-3 |
| 跨时钟域(2级) | ex2×2 | 2 | port | 2-3 |
| PLL监控 | ex3 | 1-2 | signal | 2-3 |
| 多调试信号 | ex4 | 0-1 | port | 3-5 |
| 模块组织 | ex5 | - | - | 2 |
| 综合SoC | YAML_EXAMPLES | 0-2 | mixed | 5+ |

---

## 💡 小贴士

1. **新手入门**: 从 ex1 开始，理解基本流程
2. **预览第一**: 总是先用 `--dry-run` 确认修改
3. **逐步复杂**: ex1 → ex2 → ex4 → ex3
4. **参考文档**: 遇到问题查看 YAML_EXAMPLES.md 的错误排查部分
5. **测试第一**: tests/configs/ 中的配置都经过验证

---

## 🔍 查找帮助

- **快速命令**: `examples/README.md` 的"快速参考"部分
- **详细解释**: `YAML_EXAMPLES.md` 的对应章节
- **实际例子**: `examples/ex*.yaml` 的源文件
- **运行测试**: `tests/run_tests.py` 和 `tests/configs/`
- **问题排查**: `YAML_EXAMPLES.md` 的"错误示例与诊断"

