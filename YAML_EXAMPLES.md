# RTL Modifier Tool - YAML Configuration Examples

本文档提供了多个YAML配置文件示例，展示不同的使用场景和配置方式。

---

## 目录

1. [基础概念](#基础概念)
2. [group_instances 示例](#group_instances-示例)
3. [add_feedthrough 示例](#add_feedthrough-示例)
4. [常见配置模式](#常见配置模式)
5. [错误示例与诊断](#错误示例与诊断)

---

## 基础概念

### Global Configuration

所有配置文件都必须包含全局配置部分：

```yaml
global:
  input_dir: ./rtl/src           # 输入RTL文件目录（相对或绝对路径）
  output_dir: ./rtl/out          # 输出目录（null = 原地修改）
  backup: true                   # 修改前是否备份（生成 .bak 文件）
```

**说明：**
- `input_dir`: 工具会在此目录下查找所有RTL文件
- `output_dir`:
  - 指定目录：生成修改后的文件到此目录，保留目录结构
  - `null` 或留空：原地修改输入文件
- `backup`: 仅在原地修改时有效

---

## group_instances 示例

### 示例 1: 基础模块分组（单个父模块，多个实例）

**使用场景：**
- 将DMA控制器的两个通道提取到一个wrapper中
- 简化顶层模块的结构

**配置文件：** `examples/group_dma_channels.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

group_instances:
  - wrapper_name: u_dma_channels_wrap
    wrapper_module: dma_channels_wrapper
    wrapper_file: dma_channels_wrapper.sv
    parent_file: dma_engine.sv
    instances:
      - u_dma_ch0
      - u_dma_ch1
```

**结果：**
- 新建 `dma_channels_wrapper.sv`（包含两个DMA通道实例和连接逻辑）
- 修改 `dma_engine.sv`（替换两个通道实例为一个wrapper实例）

**生成的wrapper模块会包含：**
- 外部端口：来自两个通道的共享控制信号
- 内部连接：两个通道之间的通信逻辑
- 实例化：两个原始DMA通道实例

---

### 示例 2: 多个wrapper分组（同一父模块中的多个分组）

**使用场景：**
- 对同一父模块的不同部分进行分组
- 组织复杂的层级结构

**配置文件：** `examples/group_multiple_wrappers.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

group_instances:
  # 第一个分组：DMA相关实例
  - wrapper_name: u_dma_wrap
    wrapper_module: dma_subsystem
    wrapper_file: dma_subsystem.sv
    parent_file: top.sv
    instances:
      - u_dma_ch0
      - u_dma_ch1
      - u_dma_arb

  # 第二个分组：内存相关实例
  - wrapper_name: u_mem_wrap
    wrapper_module: mem_subsystem
    wrapper_file: mem_subsystem.sv
    parent_file: top.sv
    instances:
      - u_axi_if
      - u_sram_if
      - u_mem_ctrl
```

**结果：**
- 生成两个wrapper模块
- `top.sv` 中两个分组的实例被替换为wrapper实例
- 模块复用率提高，便于集成和验证

---

## add_feedthrough 示例

### 示例 1: 最简单的组合逻辑穿通（stages=0）

**使用场景：**
- 添加调试信号穿过多个层级
- 无延迟的信号穿透

**配置文件：** `examples/feedthrough_simple_combinational.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: debug_signal
    width: 8
    path:
      # 源：来自CPU的debug_out信号
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: debug_out
        role: source

      # 穿过顶层（无延迟）
      - instance: chip_top
        file: chip_top.sv
        stages: 0

      # 目的地：到达内存控制器
      - instance: chip_top.u_mem
        file: mem_controller.sv
        role: destination
        port: debug_in
```

**生成的RTL变化：**

`chip_top.sv`:
```verilog
module chip_top (
  // ... 其他端口 ...
  input logic [7:0] debug_signal_i,     // 新增：穿入端口
  output logic [7:0] debug_signal_o     // 新增：穿出端口
);
  // ...
  assign debug_signal_o = debug_signal_i;  // 穿通逻辑
endmodule
```

`mem_controller.sv`:
```verilog
module mem_controller (
  // ... 其他端口 ...
  input logic [7:0] debug_in             // 新增：目的地端口
);
endmodule
```

---

### 示例 2: 单阶段FF穿通（stages=1）

**使用场景：**
- 在某个模块处添加单个流水线级
- 同步不同时钟域的信号

**配置文件：** `examples/feedthrough_single_ff.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: sync_signal
    width: 16
    path:
      - instance: chip_top.u_peripheral
        file: peripheral_hub.sv
        port: status_out
        role: source

      - instance: chip_top
        file: chip_top.sv
        stages: 0

      # 在内存控制器处添加1级FF
      - instance: chip_top.u_mem
        file: mem_controller.sv
        stages: 1
        clock:
          name: clk             # 使用模块的clk端口
          source: port          # clk必须已经是该模块的端口
        reset:
          name: rst_n           # 使用模块的rst_n端口
          source: port
          active_low: true      # rst_n是低有效

      - instance: chip_top.u_axi
        file: axi_interface.sv
        role: destination
        port: sync_in
```

**生成的RTL变化（mem_controller.sv）：**

```verilog
module mem_controller #(parameter DATA_WIDTH = 64) (
  input logic clk,
  input logic rst_n,
  // ... 其他端口 ...
  input logic [15:0] sync_signal_i,      // 新增：输入
  output logic [15:0] sync_signal_o      // 新增：输出
);
  logic sync_signal_ff;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sync_signal_ff <= 1'b0;
    end else begin
      sync_signal_ff <= sync_signal_i;
    end
  end

  assign sync_signal_o = sync_signal_ff;
endmodule
```

---

### 示例 3: 多阶段移位寄存器（stages=3）

**使用场景：**
- 创建3级管道延迟
- 实现数据流同步

**配置文件：** `examples/feedthrough_multi_stage_pipeline.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: data_pipe
    width: 32
    path:
      - instance: top.u_src
        file: source_module.sv
        port: data_valid
        role: source

      - instance: top
        file: top.sv
        stages: 0

      # 3级管道延迟
      - instance: top.u_proc
        file: processing_unit.sv
        stages: 3
        clock:
          name: clk
          source: port
        reset:
          name: rst
          source: port
          active_low: false    # rst是高有效

      - instance: top.u_dst
        file: destination_module.sv
        role: destination
        port: data_delayed
```

**生成的RTL变化（processing_unit.sv）：**

```verilog
module processing_unit (
  input logic clk,
  input logic rst,
  // ... 其他端口 ...
  input logic [31:0] data_pipe_i,
  output logic [31:0] data_pipe_o
);
  logic [2:0] data_pipe_pipe;  // 3级移位寄存器

  always_ff @(posedge clk or posedge rst) begin
    if (rst) begin
      data_pipe_pipe <= 3'b0;
    end else begin
      data_pipe_pipe <= {data_pipe_i, data_pipe_pipe[2:1]};
    end
  end

  assign data_pipe_o = data_pipe_pipe[2];
endmodule
```

---

### 示例 4: 使用内部时钟/复位信号

**使用场景：**
- 模块内部已有时钟但没有端口暴露
- 使用内部生成的时钟信号

**配置文件：** `examples/feedthrough_internal_clock.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: internal_clk_data
    width: 8
    path:
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: exec_data
        role: source

      - instance: chip_top
        file: chip_top.sv
        stages: 0

      # 使用模块内部的时钟信号（不是端口）
      - instance: chip_top.u_pll
        file: pll_controller.sv
        stages: 2
        clock:
          name: clk_pll         # PLL模块内部生成的时钟
          source: signal        # 来自内部逻辑，不是端口
        reset:
          name: pll_rst         # PLL内部复位信号
          source: signal

      - instance: chip_top.u_mem
        file: mem_controller.sv
        role: destination
        port: pll_data
```

**说明：**
- `source: signal` 表示信号必须已经在模块内部声明为 `logic`、`wire` 或 `reg`
- 工具会验证这些内部信号确实存在

---

### 示例 5: 无复位的FF（组合逻辑的时钟同步）

**使用场景：**
- 单纯延迟而不需要复位功能
- 低功耗设计中省略复位

**配置文件：** `examples/feedthrough_no_reset.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: clk_only_delay
    width: 16
    path:
      - instance: chip_top.u_src
        file: source.sv
        port: strobe
        role: source

      - instance: chip_top
        file: chip_top.sv
        stages: 0

      # 只有时钟，没有复位
      - instance: chip_top.u_sram
        file: sram_interface.sv
        stages: 1
        clock:
          name: clk
          source: port
        # 注意：没有reset字段

      - instance: chip_top.u_io
        file: io_controller.sv
        role: destination
```

**生成的RTL变化（sram_interface.sv）：**

```verilog
module sram_interface (
  input logic clk,
  // ... 其他端口 ...
  input logic [15:0] clk_only_delay_i,
  output logic [15:0] clk_only_delay_o
);
  logic clk_only_delay_ff;

  // 注意：没有复位分支
  always_ff @(posedge clk) begin
    clk_only_delay_ff <= clk_only_delay_i;
  end

  assign clk_only_delay_o = clk_only_delay_ff;
endmodule
```

---

### 示例 6: 深层嵌套的多信号穿通

**使用场景：**
- 多个独立的穿通信号
- 复杂的多层级设计中同时添加多个调试/监测信号

**配置文件：** `examples/feedthrough_multi_signals.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  # 信号1：指令跟踪
  - port_name: instr_trace
    width: 32
    path:
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: instr_out
        role: source
      - instance: chip_top
        file: chip_top.sv
        stages: 0
      - instance: chip_top.u_trace_buf
        file: trace_buffer.sv
        role: destination
        port: instr_in

  # 信号2：执行状态
  - port_name: exec_state
    width: 3
    path:
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: state_out
        role: source
      - instance: chip_top
        file: chip_top.sv
        stages: 0
      - instance: chip_top.u_monitor
        file: monitor.sv
        role: destination
        port: cpu_state

  # 信号3：内存地址总线
  - port_name: mem_addr_monitor
    width: 32
    path:
      - instance: chip_top.u_mem
        file: mem_controller.sv
        port: mem_addr
        role: source
      - instance: chip_top
        file: chip_top.sv
        stages: 1
        clock:
          name: clk
          source: port
      - instance: chip_top.u_analyzer
        file: analyzer.sv
        role: destination
```

**结果：**
- 同时修改6个RTL文件
- 添加3个独立的穿通路径
- 每个信号有独立的端口和逻辑

---

## 常见配置模式

### 模式 1: 调试/监测信号穿通

典型场景：在设计中添加可见信号用于验证。

```yaml
add_feedthrough:
  - port_name: debug
    width: 8
    path:
      - instance: chip_top.u_core
        file: core.sv
        port: internal_status    # 源端口必须已存在
        role: source

      - instance: chip_top
        file: top.sv
        stages: 0

      - instance: chip_top.u_debug_port
        file: debug_port.sv
        role: destination         # 目的地端口将被创建
```

### 模式 2: 时钟域穿过

在多时钟设计中跨越时钟域。

```yaml
add_feedthrough:
  - port_name: cdc_signal       # CDC = Clock Domain Crossing
    width: 1
    path:
      - instance: top.u_src_domain
        file: source.sv
        port: signal
        role: source

      - instance: top
        file: top.sv
        stages: 0

      - instance: top.u_dst_domain
        file: dest.sv
        stages: 2                  # 2级同步化
        clock:
          name: dst_clk
          source: port
        reset:
          name: dst_rst
          source: port
        role: destination
```

### 模式 3: 内部生成的时钟穿通

使用模块内部生成的时钟。

```yaml
add_feedthrough:
  - port_name: pll_monitored
    width: 16
    path:
      - instance: chip.u_pll_core
        file: pll_core.sv
        port: vco_out
        role: source

      - instance: chip
        file: chip.sv
        stages: 0

      - instance: chip.u_pll_monitor
        file: pll_monitor.sv
        stages: 1
        clock:
          name: pll_clk            # PLL内部时钟
          source: signal           # 内部信号
        reset:
          name: monitor_rst        # 监控模块复位
          source: signal
        role: destination
```

---

## 错误示例与诊断

### 错误 1: 源端口不存在

**错误配置：**
```yaml
add_feedthrough:
  - port_name: bad_signal
    width: 8
    path:
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: nonexistent_port    # ❌ 这个端口不存在
        role: source
```

**错误消息：**
```
Error: [add_feedthrough 'bad_signal'] cpu_core.sv: port 'nonexistent_port' not found
Ports found: clk, rst_n, instr_addr, debug_out
Fix: change port: to a valid port name from the list above
```

**修复：**
```yaml
port: debug_out    # ✓ 使用实际存在的端口
```

---

### 错误 2: FF但无时钟配置

**错误配置：**
```yaml
add_feedthrough:
  - port_name: pipe_signal
    width: 8
    path:
      - instance: chip_top.u_src
        file: source.sv
        port: data
        role: source

      - instance: chip_top.u_pipe
        file: pipe.sv
        stages: 2                  # ❌ stages=2 需要时钟
        # 缺少 clock 配置！
```

**错误消息：**
```
Error: Configuration validation failed:
add_feedthrough[0].path[1]: stages=2 requires a 'clock:' declaration
Fix: Add clock section with name and source fields
```

**修复：**
```yaml
stages: 2
clock:
  name: clk
  source: port
```

---

### 错误 3: 时钟信号不存在

**错误配置：**
```yaml
- instance: chip_top.u_proc
  file: processor.sv
  stages: 1
  clock:
    name: clk_wrong              # ❌ 这个时钟不存在
    source: port
```

**错误消息：**
```
Error: [add_feedthrough] processor.sv: clock port 'clk_wrong' not found in module 'processor'
Ports found: clk, rst_n, data_in, data_out
Fix: change clock.name to 'clk', or add 'input clk_wrong' to processor.sv port list
```

**修复：**
```yaml
clock:
  name: clk                      # ✓ 使用实际的端口
  source: port
```

---

### 错误 4: 目的地端口冲突

**错误配置：**
```yaml
- instance: chip_top.u_axi
  file: axi_interface.sv
  role: destination
  port: axi_awaddr              # ❌ axi_awaddr 已经是该模块的端口
```

**错误消息：**
```
Error: [add_feedthrough] axi_interface.sv: port name 'axi_awaddr' already exists
Existing ports: clk, rst_n, axi_awaddr, axi_wdata
Fix: use a different port name or add a custom port name manually
```

**修复：**
```yaml
port: debug_axi_addr            # ✓ 使用不冲突的新端口名
```

---

## 运行配置文件

### 基础命令

```bash
# 执行配置文件
python -m rtl_modifier --config config.yaml

# 详细输出
python -m rtl_modifier --config config.yaml --verbose

# 预览（不修改文件）
python -m rtl_modifier --config config.yaml --dry-run

# 原地修改（备份自动生成）
python -m rtl_modifier --config config.yaml --in-place

# 指定输出目录
python -m rtl_modifier --config config.yaml --output-dir ./output
```

### 仅运行特定操作

```bash
# 仅运行 group_instances
python -m rtl_modifier --config config.yaml --op group_instances

# 仅运行 add_feedthrough
python -m rtl_modifier --config config.yaml --op add_feedthrough

# 运行所有操作（默认）
python -m rtl_modifier --config config.yaml --op all
```

---

## 完整示例：综合设计

**场景：** 为一个多时钟 SoC 设计添加调试基础设施

**配置文件：** `examples/comprehensive_soc_debug.yaml`

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/debug_output
  backup: true

# 第一步：组织子系统
group_instances:
  - wrapper_name: u_cpu_subsystem
    wrapper_module: cpu_subsystem
    wrapper_file: cpu_subsystem.sv
    parent_file: soc_top.sv
    instances:
      - u_cpu_core
      - u_cpu_cache
      - u_cpu_mmu

  - wrapper_name: u_mem_subsystem
    wrapper_module: mem_subsystem
    wrapper_file: mem_subsystem.sv
    parent_file: soc_top.sv
    instances:
      - u_main_mem
      - u_mem_controller
      - u_ecc

# 第二步：添加调试信号
add_feedthrough:
  # CPU状态穿通
  - port_name: cpu_state_trace
    width: 16
    path:
      - instance: soc_top.u_cpu_subsystem.u_cpu_core
        file: cpu_core.sv
        port: state_out
        role: source

      - instance: soc_top.u_cpu_subsystem
        file: cpu_subsystem.sv
        stages: 0

      - instance: soc_top
        file: soc_top.sv
        stages: 0

      - instance: soc_top.u_debug_hub
        file: debug_hub.sv
        role: destination

  # 内存访问穿通（跨时钟域）
  - port_name: mem_activity_monitor
    width: 8
    path:
      - instance: soc_top.u_mem_subsystem.u_mem_controller
        file: mem_controller.sv
        port: activity
        role: source

      - instance: soc_top.u_mem_subsystem
        file: mem_subsystem.sv
        stages: 0

      - instance: soc_top
        file: soc_top.sv
        stages: 2
        clock:
          name: debug_clk
          source: port
        reset:
          name: sys_rst
          source: port

      - instance: soc_top.u_performance_monitor
        file: perf_monitor.sv
        role: destination
```

此配置同时演示了两个主要功能：组织层级 + 添加穿通信号。

---

## 提示与最佳实践

1. **使用相对路径：** 文件路径相对于 `input_dir`
2. **验证端口名：** 运行 `--dry-run` 预览修改
3. **备份原文件：** 总是设置 `backup: true`
4. **命名规范：**
   - 源端口：`*_out`, `*_valid`
   - 目的端口：`*_in`, `*_ready`
   - 穿通信号：`*_i`（输入），`*_o`（输出）
5. **复杂设计：** 分多个YAML文件，逐步执行

