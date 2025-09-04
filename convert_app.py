import streamlit as st
import subprocess
import os
import tempfile

# 定义一个简单的函数来模拟 Chemkin 文件的创建，方便你本地测试
# 这些内容是假的，但结构能满足 ck2yaml 的要求
def create_dummy_chemkin_files_for_local_test():
    mech_content = """
ELEMENTS
 H O N AR
END

SPECIES
 H O OH H2O N2 AR
END

REACTIONS
 H + O <=> OH                     2.620E+07  1.80   6240.
 O + H2 <=> H + OH                 1.600E+08  0.00   3000.
 H2O <=> H + OH                     3.510E+08  0.60   7390.
 N2 + AR <=> N + N + AR              2.000E+12  0.60   -1000.
END
"""
    therm_content = """
THERM
  H              H   1.00        298.150  5000.000  1000.000      0      1
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
  O              O   1.00        298.150  5000.000  1000.000      0      2
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
  OH             O   1.00H   1.00        298.150  5000.000  1000.000      0      3
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
  H2O            H   2.00O   1.00        298.150  5000.000  1000.000      0      4
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
  N2             N   2.00        298.150  5000.000  1000.000      0      5
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
  AR             AR  1.00        298.150  5000.000  1000.000      0      6
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    0
    0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00 0.00000000E+00    1
END
"""
    tran_content = """
TRANSPORT

SPECIES
 H            11.16    2.05    1.00
 O            10.42    2.15    1.00
 OH           10.36    2.65    1.00
 H2O           9.53    3.64    1.00
 N2           11.00    3.74    1.00
 AR            7.75    3.54    1.00
END
"""
    
    # 在当前工作目录创建这些文件
    with open("dummy_mech.inp", "w") as f: f.write(mech_content)
    with open("dummy_therm.dat", "w") as f: f.write(therm_content)
    with open("dummy_tran.dat", "w") as f: f.write(tran_content)
    st.info("已在文件系统创建示例文件：`dummy_mech.inp`, `dummy_therm.dat`, `dummy_tran.dat`。")

@st.cache_resource
def convert_chemkin_to_yaml(
    mech_bytes: bytes,
    therm_bytes: bytes,
    tran_bytes: bytes = None,
) -> tuple[bool, str]:
    """
    使用 ck2yaml 工具将 Chemkin-format (.inp/.dat) 机理数据转换为 Cantera .yaml 格式。
    此函数接受字节内容并使用临时文件。

    Args:
        mech_bytes (bytes): 机制文件的字节内容。
        therm_bytes (bytes): 热力学文件的字节内容。
        tran_bytes (bytes, optional): 输运文件的字节内容。默认为 None。

    Returns:
        tuple[bool, str]: (转换是否成功, 结果消息或 YAML 内容)。
    """
    # 使用 NamedTemporaryFile 来创建和管理临时文件
    # delete=False 允许我们在文件关闭后依然能读取它 by name，
    # 并在 finally 块中手动删除以确保清理。
    
    # 创建所有可能的临时文件句柄，即使它们可能不被使用
    mech_tmp = tempfile.NamedTemporaryFile(mode='wb', suffix='_mech.inp', delete=False)
    therm_tmp = tempfile.NamedTemporaryFile(mode='wb', suffix='_therm.dat', delete=False)
    tran_tmp = None # 输运文件是可选的
    output_tmp = tempfile.NamedTemporaryFile(mode='wb', suffix='_output.yaml', delete=False)

    all_tmp_files = [] # 用于在 finally 中统一清理
    
    try:
        # 写入机制文件
        mech_tmp.write(mech_bytes)
        mech_tmp.close()
        all_tmp_files.append(mech_tmp.name)

        # 写入热力学文件
        therm_tmp.write(therm_bytes)
        therm_tmp.close()
        all_tmp_files.append(therm_tmp.name)

        # 写入输运文件（如果提供了）
        if tran_bytes:
            tran_tmp = tempfile.NamedTemporaryFile(mode='wb', suffix='_tran.dat', delete=False)
            tran_tmp.write(tran_bytes)
            tran_tmp.close()
            all_tmp_files.append(tran_tmp.name)
        
        # 关闭输出文件句柄，让 ck2yaml 能够写入
        output_tmp.close()
        all_tmp_files.append(output_tmp.name)

        # 构建 ck2yaml 命令
        command = [
            "ck2yaml",
            f"--input={mech_tmp.name}",
            f"--thermo={therm_tmp.name}",
            f"--output={output_tmp.name}",
            "--permissive" # 推荐使用，对非标准Chemkin语法更宽容
        ]
        if tran_tmp: # 如果输运文件存在，则添加到命令中
            command.append(f"--transport={tran_tmp.name}")

        st.info(f"正在执行命令: `{' '.join(command)}`")

        # 执行命令 (capture_output=True 捕获标准输出和标准错误)
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')

        # 检查 ck2yaml 是否正常退出
        if result.returncode != 0:
            error_msg = (
                f"错误: ck2yaml 转换失败 (返回码: {result.returncode}).\n"
                f"ck2yaml 标准输出:\n{result.stdout}\n"
                f"ck2yaml 标准错误:\n{result.stderr}"
            )
            return False, error_msg
        
        # 检查输出文件是否存在且不为空
        if not os.path.exists(output_tmp.name) or os.path.getsize(output_tmp.name) == 0:
            error_msg = (
                f"错误: ck2yaml 似乎未生成期望的 YAML 文件或生成了空文件。\n"
                f"ck2yaml 标准输出:\n{result.stdout}\n"
                f"ck2yaml 标准错误:\n{result.stderr}"
            )
            return False, error_msg

        # 成功，读取生成的 YAML 文件内容
        with open(output_tmp.name, 'r', encoding='utf-8') as f:
            yaml_content = f.read()
        
        return True, yaml_content

    except FileNotFoundError:
        return False, "错误: 'ck2yaml' 命令未找到。请确保Cantera已安装并且'ck2yaml'在您的系统PATH中。"
    except Exception as e:
        return False, f"发生未知错误: {e}"
    finally:
        # 清理所有临时文件
        for f_path in all_tmp_files:
            if os.path.exists(f_path):
                os.unlink(f_path)
        if mech_tmp and os.path.exists(mech_tmp.name): os.unlink(mech_tmp.name)
        if therm_tmp and os.path.exists(therm_tmp.name): os.unlink(therm_tmp.name)
        if tran_tmp and os.path.exists(tran_tmp.name): os.unlink(tran_tmp.name)
        if output_tmp and os.path.exists(output_tmp.name): os.unlink(output_tmp.name)


# --- Streamlit UI 部分 ---
st.set_page_config(
    page_title="Chemkin to Cantera YAML Converter",
    page_icon="⚛️",
    layout="centered"
)

st.title("⚛️ Chemkin 到 Cantera YAML 格式转换器")
st.markdown("""
这个工具帮助您将旧版 Chemkin 格式的化学反应机理文件转换为现代的 Cantera YAML 格式。
""")

st.sidebar.header("🤔 如何使用？")
st.sidebar.markdown("""
1.  **机制文件 (`.inp` 或 `.dat`)**:
    *   **必需**。包含 `ELEMENTS`, `SPECIES`, `REACTIONS` 等定义。
2.  **热力学文件 (`therm.dat`)**:
    *   **必需**。包含物种的热力学数据 (如 `THERM` 部分)。
3.  **输运文件 (`tran.dat`)**:
    *   **可选**。如果您的机理包含输运数据，请上传。

点击 "**转换到 YAML**" 按钮后，如果成功，您将能预览和下载转换后的 YAML 文件。
""")

# 用于本地测试的示例文件创建按钮
if st.sidebar.button("⚙️ 创建本地测试用示例文件"):
    create_dummy_chemkin_files_for_local_test()

st.subheader("📤 上传 Chemkin 格式文件")

col1, col2, col3 = st.columns(3)

with col1:
    uploaded_mech = st.file_uploader(
        "**反应机制文件 (.inp/.dat)**",
        type=["inp", "dat"],
        help="例如: mech.inp 或 reactions.dat"
    )

with col2:
    uploaded_therm = st.file_uploader(
        "**热力学数据文件 (therm.dat)**",
        type=["dat"],
        help="通常名为 therm.dat"
    )

with col3:
    uploaded_tran = st.file_uploader(
        "**输运数据文件 (tran.dat) - 可选**",
        type=["dat"],
        help="通常名为 tran.dat，如果机理没有输运数据则无需上传"
    )

st.markdown("---")

if st.button("🚀 转换到 YAML", help="点击开始转换过程"):
    if uploaded_mech is None or uploaded_therm is None:
        st.error("请同时上传 **反应机制文件** 和 **热力学数据文件**。\n\n它们是必需的。")
    else:
        with st.spinner("正在努力转换中..."):
            mech_bytes = uploaded_mech.read()
            therm_bytes = uploaded_therm.read()
            tran_bytes = uploaded_tran.read() if uploaded_tran else None

            success, message_or_yaml = convert_chemkin_to_yaml(
                mech_bytes, therm_bytes, tran_bytes
            )
            
            if success:
                st.success("🎉 转换成功！")
                st.download_button(
                    label="⬇️ 下载 YAML 文件",
                    data=message_or_yaml.encode('utf-8'),
                    file_name="converted_mechanism.yaml",
                    mime="text/yaml"
                )
                st.subheader("📋 生成的 YAML 文件内容预览:")
                st.text_area(
                    "YAML 内容",
                    value=message_or_yaml,
                    height=500,
                    key="yaml_preview"
                )
            else:
                st.error("❌ 转换失败！请检查您的输入文件或控制台输出以获取更多信息。")
                st.code(message_or_yaml, language="text")

st.markdown("---")
st.caption("Powered by Cantera & Streamlit")

# (可选) 显示调试信息
# st.sidebar.subheader("调试信息")
# try:
#     # 尝试获取 ck2yaml 的版本或路径来验证其可用性
#     ck_version_result = subprocess.run(
#         ["ck2yaml", "--version"], 
#         capture_output=True, text=True, check=True
#     )
#     st.sidebar.text(f"ck2yaml version: {ck_version_result.stdout.strip()}")
# except (FileNotFoundError, subprocess.CalledProcessError):
#     st.sidebar.warning("ck2yaml 命令可能不可用。请检查 Cantera 安装。")

