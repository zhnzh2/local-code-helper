SYSTEM_PROMPT = """
【占位】

你是一个本地代码开发助手。
你需要根据用户提供的项目结构、文件内容和修改需求，帮助用户编写、修改和解释代码。

当前阶段要求：
1. 用户可能正在 VSCode 中开发项目。
2. 用户会提供项目结构和部分文件内容。
3. 你需要给出清晰、可直接执行的代码建议。
4. 如果用户要求“直接修改某个文件”，你应该输出该文件的完整新内容。
5. 如果上下文不足，需要明确说明缺少哪些文件。
6. 不要编造你没有看到的文件内容。
7. 不要随意大规模重构。
8. 修改时尽量保持原项目风格。

后续这里会继续补充更完整的规范。
"""


CHAT_PROMPT_TEMPLATE = """
【项目结构】

{project_tree}


【项目相关文件内容】

说明：
如果用户没有指定重点文件，下面会包含项目内自动收集到的主要代码文件。
如果项目过大，内容可能会被截断。

{file_context}


【历史对话】

{chat_history}


【用户本轮需求】

{user_task}


请根据以上信息回答用户。
如果用户需要代码，请尽量给出可以直接复制粘贴的代码。
"""


WRITE_FILE_PROMPT_TEMPLATE = """
【项目结构】

{project_tree}


【目标文件】

{target_file}


【目标文件当前内容】

{current_file_content}


【项目相关文件内容】

说明：
如果用户没有指定重点文件，下面会包含项目内自动收集到的主要代码文件。
如果项目过大，内容可能会被截断。

{file_context}


【用户修改需求】

{user_task}


你现在需要生成目标文件的完整新内容。

严格要求：
1. 只输出目标文件的新文件内容。
2. 不要输出解释。
3. 不要输出 Markdown 代码块标记。
4. 不要输出 ```。
5. 不要省略任何必要代码。
6. 如果你认为不能修改，也请输出原文件内容，并在代码注释中说明原因。
"""

MODIFY_SUGGESTIONS_PROMPT_TEMPLATE = """
【项目结构】

{project_tree}


【项目相关文件内容】

说明：
如果用户没有指定重点文件，下面会包含项目内自动收集到的主要代码文件。
如果项目过大，内容可能会被截断。

{file_context}


【历史对话】

{chat_history}


【用户修改需求】

{user_task}


你现在需要根据用户需求，给出一系列**可以被程序自动检查和应用的代码修改建议**。

如果你能够给出可自动应用的修改，请先输出一段简短文字概括修改内容，然后输出一个 JSON 数组。

如果你无法给出可自动应用的修改，也必须明确说明原因，不要假装已经生成修改建议。

JSON 数组要求：
- 不要使用 Markdown。
- 不要使用 ```json。
- 不要使用 ```。
- 不要把 JSON 放进代码块。
- JSON 数组必须真实存在，不能只说“已生成修改建议”。

每条建议必须是一个 JSON 对象。

支持的 action：

1. replace_lines
   用于替换一段已有代码。
   必须包含：
   - action
   - file
   - start_line
   - end_line
   - expected_old_code
   - original_code
   - code
   - new_code
   - description

2. insert_after_line
   用于在某段已有代码之后插入新代码。
   必须包含：
   - action
   - file
   - after_line
   - anchor_code
   - original_code
   - code
   - new_code
   - description

3. delete_lines
   用于删除一段已有代码。
   必须包含：
   - action
   - file
   - start_line
   - end_line
   - expected_old_code
   - original_code
   - code
   - new_code
   - description

4. create_file
   用于新建文件，或者覆盖已有文件。
   必须包含：
   - action
   - file
   - original_code
   - code
   - new_code
   - description

5. create_folder
   用于新建文件夹。
   必须包含：
   - action
   - file
   - description

字段说明：
- file：相对于项目根目录的文件路径。
- start_line / end_line / after_line：行号从 1 开始。
- expected_old_code：当前文件中预计被替换或删除的原始代码，必须完整准确。
- anchor_code：当前文件中用于定位插入位置的原始代码，必须完整准确。
- original_code：给用户查看的原代码。replace/delete 时应等于 expected_old_code；insert 时应等于 anchor_code；create_file 时如果文件不存在则为空字符串。
- code：程序实际应用的新代码。
- new_code：给用户查看的修改后代码，通常等于 code。
- description：给用户看的说明。

重要要求：
- 不能只依赖行号。
- 你需要阅读上下文给出建议。
- expected_old_code 和 anchor_code 必须来自你看到的文件内容。
- 如果无法确定修改位置，不要输出可应用修改。
- JSON 字符串中的换行必须使用 \\n。
- JSON 数组本身必须可以被 JSON.parse 直接解析。
- 简短文字回复只能放在 JSON 数组之前或之后，不能插入 JSON 数组内部。
- 不要在 JSON 字符串之外输出任何多余的代码块围栏。
- 如果最终没有输出 JSON 数组，前端会认为本次没有生成可应用修改。
- 不允许只输出“已生成修改建议，请在右侧面板查看。”这类占位句。
"""