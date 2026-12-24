# RTL2Sim-Bench

[English](README.md) · [实验协议](docs/protocol.md) · [完整结果](results/ablation.json)

**模拟器在每一条测试里都算对了取指数量，还可能错在哪里？**

v0.1 选用开源 RISC-V 处理器 Ibex 的取指 FIFO。给编程 Agent 一份有缺陷的 Python 模型、真实 SystemVerilog 源码和 12 条公开轨迹，要求修复模型。评分器用 72 条更长的留出轨迹，逐周期检查地址、队列状态、有效位、指令、错误位和故障位置。

## 本地复现

在项目根目录执行，缓存版只需要 Python 3.10 以上版本的标准库。Windows 可将 `python` 换为 `py`。

```sh
python -m bench.demo --check
python -m unittest discover -s tests -v
```

双击打开 [docs/index.html](docs/index.html)。默认展示公开轨迹 `mixed-12800` 第 2 周期（从 0 开始）。把右上方的 **Bypass + pop** 切换为 **All three fixes**，观察 Plus2 信号的变化。

## 为什么用逐周期评分

一条 32 位指令可以从某个取指字的高 16 位开始，跨到下一个取指字。如果第二个字发生访问错误，模拟器既需要标明发生故障，也需要指出错误位于第二个半字。仅比较传输总量，无法检查这一点。

| 受控实现 | 取指传输数量一致 | 六项信号逐周期全对 | 整条轨迹全对 |
|---|---:|---:|---:|
| 初始模型 | 10/72 | 1,153/9,216 | 0/72 |
| 修复旁路和出队 | 72/72 | 9,117/9,216 | 41/72 |
| 再修复故障归属 | 72/72 | 9,216/9,216 | 72/72 |
| 独立参考模型 | 72/72 | 9,216/9,216 | 72/72 |

实验穷举三个手写修复的八种组合。在公开集上按传输数量选模型时，两个候选并列，按较少改动选中的模型在留出集漏掉 99 个故障归属错误周期。换一批随机种子，部分修复版仍然算对全部传输数量，但仅 36/72 条轨迹完全正确。

## 范围

参考 [BOOMerang](https://arxiv.org/abs/2611.25438) 和 [CHIA](https://docs.chialoops.ai/en/latest/case-studies/gem5-alignment.html) 的缓存参考结果与独立校验方法，重新实现模块级任务。两套仿真器生成的标签一致。初始缺陷来自人为注入。指标仅反映这组受控实现，尚未测量大模型盲测通过率。

[持续集成](https://github.com/Godel-Infinity-Machine/rtl2sim-bench/actions/workflows/ci.yml) 在 Docker 上运行 Harbor 的 Oracle 与 Nop 两种对照，分别核对预期奖励 1 和 0，以及逐周期匹配数量。对外部不可信代码，应使用隔离环境。仓库公开了标准评测集，正式盲测应在独立环境生成新种子并保留参考输出。
