# RTL Modifier - 配置文件使用指南

## 快速开始

### 1. 基础命令

```bash
# 查看帮助
python -m rtl_modifier --help

# 执行配置文件
python -m rtl_modifier --config config.yaml

# 详细输出（显示所有操作）
python -m rtl_modifier --config config.yaml --verbose

# 预览模式（不修改文件）
python -m rtl_modifier --config config.yaml --dry-run

# 指定输出目录
python -m rtl_modifier --config config.yaml --output-dir ./output

# 原地修改（自动备份）
python -m rtl_modifier --config config.yaml --in-place

# 仅运行特定操作
python -m rtl_modifier --config config.yaml --op add_feedthrough
python -m rtl_modifier --config config.yaml --op group_instances
```

---

## 示例文件说明

### ex1_basic_combinational.yaml
**主题：** 组合逻辑穿通
**难度：** ⭐ 初级
**特点：**
- 最简单的穿通场景
- stages=0（无延迟）
- 3个模块修改

**学习要点：**
- 源端口必须已存在
- 目的地端口将被自动创建
- 穿通逻辑：`assign output = input;`

**运行：**
```bash
python -m rtl_modifier --config examples/ex1_basic_combinational.yaml --verbose
```

---

### ex2_single_ff_stage.yaml
**主题：** 单阶段流水线（FF同步化）
**难度：** ⭐⭐ 中级
**特点：**
- stages=1（单个寄存器）
- 使用时钟和复位
- 从端口获取时钟/复位

**学习要点：**
- 如何配置 clock 和 reset
- clock/reset 的 source: port
- 生成 always_ff 块
- 复位逻辑（active_low, reset_value）

**运行：**
```bash
python -m rtl_modifier --config examples/ex2_single_ff_stage.yaml --verbose
```

**生成的RTL示例：**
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

### ex3_internal_signals.yaml
**主题：** 使用内部信号作为时钟/复位
**难度：** ⭐⭐⭐ 高级
**特点：**
- source: signal（不是 port）
- 时钟/复位来自模块内部逻辑
- 适合已有PLL或时钟生成器的模块

**学习要点：**
- clock/reset 的两种 source：port vs signal
- source: signal 要求信号已在模块内声明
- 工具会验证内部信号的存在

**关键差异：**

| 配置 | source: port | source: signal |
|------|-------------|----------------|
| 验证目标 | 端口列表 | 内部wire/logic |
| 适用场景 | 标准端口 | 内部生成的信号 |
| 端口修改 | 不修改 | 不修改 |

---

### ex4_multi_signals.yaml
**主题：** 多个独立穿通信号
**难度：** ⭐⭐ 中级
**特点：**
- 单个配置文件多条信号
- 不同宽度和路径
- 混合stages配置

**学习要点：**
- 如何管理多个穿通
- 每条信号独立处理
- 文件可能被多次修改（多条信号穿过同一模块）

**执行流程：**
1. 处理 instr_trace（8位，stages=0）
2. 处理 exec_status（3位，stages=0）
3. 处理 mem_valid（1位，stages=1）

每条信号独立添加端口和逻辑，所有修改合并到最终文件。

---

### ex5_group_instances.yaml
**主题：** 实例分组
**难度：** ⭐ 初级
**特点：**
- group_instances 操作
- 简化模块结构
- 创建新wrapper模块

**学习要点：**
- wrapper_module vs wrapper_file
- parent_file 中要替换的实例
- 自动生成wrapper和连接逻辑

---

## 常见任务示例

### 任务1: 添加调试端口

**场景：** 想要把CPU的内部信号暴露到顶层

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/debug_out

add_feedthrough:
  - port_name: cpu_debug
    width: 8
    path:
      - instance: top.u_cpu
        file: cpu.sv
        port: internal_signal
        role: source

      - instance: top
        file: top.sv
        stages: 0

      - instance: top
        file: top.sv
        role: destination
        port: debug_port
```

### 任务2: 跨时钟域同步

**场景：** 在两个不同时钟域之间同步信号

```yaml
add_feedthrough:
  - port_name: cdc
    width: 1
    path:
      - instance: top.u_clk1_domain
        file: domain1.sv
        port: signal_out
        role: source

      - instance: top
        file: top.sv
        stages: 2                    # 2级同步

      - instance: top.u_clk2_domain
        file: domain2.sv
        stages: 2
        clock:
          name: clk2
          source: port
        reset:
          name: rst2
          source: port
        role: destination
```

### 任务3: 组织复杂设计

**场景：** 将大型顶层模块分解为多个子系统

```yaml
group_instances:
  - wrapper_name: u_cpu_group
    wrapper_module: cpu_subsystem
    wrapper_file: cpu_subsystem.sv
    parent_file: top.sv
    instances:
      - u_cpu_core
      - u_icache
      - u_dcache
      - u_mmu

  - wrapper_name: u_mem_group
    wrapper_module: mem_subsystem
    wrapper_file: mem_subsystem.sv
    parent_file: top.sv
    instances:
      - u_main_mem
      - u_mem_ctrl
      - u_ecc
```

---

## 调试技巧

### 技巧1: 使用 --dry-run 预览

```bash
# 先预览，不实际修改
python -m rtl_modifier --config config.yaml --dry-run

# 检查输出是否符合预期
# 然后再实际执行
python -m rtl_modifier --config config.yaml
```

### 技巧2: 详细输出帮助诊断

```bash
# 显示所有解析过程
python -m rtl_modifier --config config.yaml --verbose

# 查看：
# - 模块解析结果
# - 端口检测
# - 信号添加过程
```

### 技巧3: 逐个执行操作

```bash
# 先执行分组
python -m rtl_modifier --config config.yaml --op group_instances

# 后执行穿通
python -m rtl_modifier --config config.yaml --op add_feedthrough
```

### 技巧4: 检查生成的RTL

```bash
# 查看修改后的文件
cat output/chip_top.sv

# 验证语法
iverilog -t null output/*.sv

# 对比原文件
diff rtl/src/chip_top.sv output/chip_top.sv
```

---

## 常见错误排查

### 错误1: "port not found"

**原因：** 配置中指定的端口在模块中不存在

**解决：**
1. 检查端口名拼写
2. 运行 `--verbose` 查看已检测到的端口
3. 查看源RTL文件验证端口确实存在

### 错误2: "stages requires clock"

**原因：** stages > 0 但没有配置 clock

**解决：**
```yaml
stages: 1
clock:
  name: clk
  source: port
```

### 错误3: "signal not found"

**原因：** source: signal 的信号在模块内不存在

**解决：**
1. 验证信号是否已在模块内声明为 logic/wire/reg
2. 检查信号名拼写
3. 确认使用了正确的 source 类型

### 错误4: "instance not found"

**原因：** group_instances 中的实例名不存在

**解决：**
1. 查看源RTL的实例化列表
2. 确认实例名准确
3. 运行 --verbose 查看检测到的实例

---

## 快速参考

### 最小化配置

最简单的有效配置：

```yaml
global:
  input_dir: ./rtl

add_feedthrough:
  - port_name: signal
    width: 1
    path:
      - instance: top.u_src
        file: src.sv
        port: out
        role: source
      - instance: top
        file: top.sv
        stages: 0
      - instance: top.u_dst
        file: dst.sv
        role: destination
```

### 完整参考

所有可能的字段：

```yaml
global:
  input_dir: ./rtl/src                # 必需
  output_dir: ./rtl/out               # 可选（null = 原地修改）
  backup: true                        # 可选（默认 false）

group_instances:
  - wrapper_name: string              # 必需
    wrapper_module: string            # 必需
    wrapper_file: string              # 必需
    parent_file: string               # 必需
    instances: [string]               # 必需

add_feedthrough:
  - port_name: string                 # 必需
    width: int                        # 必需（默认1）
    path:
      - instance: string              # 必需
        file: string                  # 必需
        port: string                  # 源必需，目标可选
        role: source|destination|null # source/destination/null(穿通)
        stages: int                   # 可选（默认0）
        clock:                        # stages>0时必需
          name: string
          source: port|signal
        reset:                        # 可选
          name: string
          source: port|signal
          active_low: bool            # 默认true
          reset_value: int            # 默认0
```

---

## 运行示例

### 运行所有示例

```bash
cd rtl-edit

# 示例1
python -m rtl_modifier --config examples/ex1_basic_combinational.yaml

# 示例2
python -m rtl_modifier --config examples/ex2_single_ff_stage.yaml

# 示例3（会失败，仅用于演示语法）
python -m rtl_modifier --config examples/ex3_internal_signals.yaml --dry-run

# 示例4
python -m rtl_modifier --config examples/ex4_multi_signals.yaml --verbose

# 示例5
python -m rtl_modifier --config examples/ex5_group_instances.yaml
```

### 检查结果

```bash
# 查看修改后的文件
ls -la tests/rtl/out/example*/

# 对比修改内容
diff tests/rtl/src/chip_top.sv tests/rtl/out/example1/chip_top.sv
```

---

## 更多帮助

- 详细YAML文档：参看 `YAML_EXAMPLES.md`
- 完整API文档：参看 `README.md`
- 测试配置：参看 `tests/configs/` 目录
- 提交Issue：https://github.com/luomin1-lixiang/rtl-edit/issues

