import sys
import os
import random
import pandas as pd
import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                             QFileDialog, QMessageBox, QGroupBox, QCheckBox,
                             QRadioButton, QButtonGroup)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont


class PMPExamApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PMP 模拟考试系统 (支持单/多选 + 内置案例 + 解析)")
        self.setGeometry(100, 100, 1000, 950)

        # 全局变量
        self.questions_data = []
        self.current_question_index = 0
        self.score = 0
        self.user_answers = {}  # {index: [list of answer chars]}

        # 模式变量
        self.exam_mode = "exam"

        # 计时相关变量
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_timer_display)
        self.start_time = None
        self.elapsed_seconds = 0

        # 初始化界面
        self.init_ui()
        self.load_default_questions()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- 顶部菜单栏/工具栏 ---
        top_layout = QHBoxLayout()

        # 模式选择
        self.mode_group = QButtonGroup()
        self.rb_exam = QRadioButton("考试模式 (180题/终交)")
        self.rb_practice = QRadioButton("练习模式 (即时反馈)")
        self.rb_exam.setChecked(True)
        self.mode_group.addButton(self.rb_exam, 0)
        self.mode_group.addButton(self.rb_practice, 1)

        self.rb_exam.clicked.connect(lambda: self.set_mode("exam"))
        self.rb_practice.clicked.connect(lambda: self.set_mode("practice"))

        top_layout.addWidget(self.rb_exam)
        top_layout.addWidget(self.rb_practice)
        top_layout.addStretch()

        # 按钮组
        self.btn_load_builtin = QPushButton("加载内置案例")
        self.btn_load_builtin.clicked.connect(self.load_default_questions)
        self.btn_load_builtin.setStyleSheet("background-color: #9C27B0; color: white; padding: 5px;")

        self.btn_export_template = QPushButton("导出模板")
        self.btn_export_template.clicked.connect(self.export_template)
        self.btn_export_template.setStyleSheet("background-color: #FF9800; color: white; padding: 5px;")

        self.btn_load = QPushButton("导入题库 (Excel)")
        self.btn_load.clicked.connect(self.import_questions)
        self.btn_load.setStyleSheet("background-color: #4CAF50; color: white; padding: 5px;")

        self.btn_start = QPushButton("开始考试")
        self.btn_start.clicked.connect(self.start_exam)
        self.btn_start.setStyleSheet("background-color: #2196F3; color: white; padding: 5px; font-weight: bold;")

        self.btn_submit = QPushButton("提交试卷")
        self.btn_submit.clicked.connect(self.submit_exam)
        self.btn_submit.setStyleSheet("background-color: #f44336; color: white; padding: 5px; font-weight: bold;")
        self.btn_submit.setEnabled(False)

        self.lbl_timer = QLabel("耗时: 00:00:00")
        self.lbl_timer.setFont(QFont("Arial", 10, QFont.Bold))
        self.lbl_timer.setAlignment(Qt.AlignRight)

        self.lbl_status = QLabel("状态: 就绪")
        self.lbl_status.setFont(QFont("Arial", 10))

        top_layout.addWidget(self.btn_load_builtin)
        top_layout.addWidget(self.btn_export_template)
        top_layout.addWidget(self.btn_load)
        top_layout.addWidget(self.btn_start)
        top_layout.addWidget(self.btn_submit)
        top_layout.addWidget(self.lbl_timer, stretch=1)
        top_layout.addWidget(self.lbl_status)

        main_layout.addLayout(top_layout)

        # --- 考试区域 ---
        self.exam_widget = QWidget()
        self.exam_widget.setVisible(False)
        exam_layout = QVBoxLayout(self.exam_widget)

        # 题目显示区
        self.q_group = QGroupBox("题目内容")
        q_layout = QVBoxLayout()

        self.lbl_question_text = QTextBrowser()
        self.lbl_question_text.setFont(QFont("Microsoft YaHei", 12))
        self.lbl_question_text.setOpenLinks(False)

        # 题型提示标签
        self.lbl_question_type = QLabel("")
        self.lbl_question_type.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.lbl_question_type.setStyleSheet("color: #666; margin-bottom: 5px;")

        # --- 新增：反馈与解析显示区域 ---
        self.feedback_layout = QVBoxLayout()

        # 对错提示标签
        self.lbl_feedback = QLabel("")
        self.lbl_feedback.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.lbl_feedback.setAlignment(Qt.AlignCenter)
        self.lbl_feedback.setVisible(False)
        self.lbl_feedback.setStyleSheet(
            "background-color: #f0f0f0; padding: 10px; border-radius: 5px; border: 1px solid #ccc;")

        # --- 新增：解析文本标签 ---
        self.lbl_explanation = QLabel("")
        self.lbl_explanation.setFont(QFont("Microsoft YaHei", 10))
        self.lbl_explanation.setWordWrap(True)
        self.lbl_explanation.setVisible(False)  # 默认隐藏，只有确认答案或提交后才显示
        self.lbl_explanation.setStyleSheet(
            "background-color: #e3f2fd; padding: 10px; border-radius: 5px; border-left: 5px solid #2196F3; margin-top: 5px;")
        self.lbl_explanation.setTextFormat(Qt.RichText)

        self.feedback_layout.addWidget(self.lbl_feedback)
        self.feedback_layout.addWidget(self.lbl_explanation)

        # 将反馈布局放入主布局，位于题目和选项之间
        q_layout.addWidget(self.lbl_question_type)
        q_layout.addWidget(self.lbl_question_text)
        # 插入反馈和解析区域
        q_layout.addLayout(self.feedback_layout)

        self.q_group.setLayout(q_layout)
        exam_layout.addWidget(self.q_group)

        # --- 选项区 ---
        self.options_group = QGroupBox("选项")
        options_layout = QVBoxLayout()

        # 使用 QCheckBox 作为基础
        self.options_buttons = []

        for i in range(10):
            checkbox = QCheckBox()
            checkbox.setFont(QFont("Microsoft YaHei", 11))
            checkbox.clicked.connect(self.on_option_clicked)
            self.options_buttons.append(checkbox)
            options_layout.addWidget(checkbox)

        self.options_group.setLayout(options_layout)
        exam_layout.addWidget(self.options_group)

        # --- 底部导航与控制 ---
        nav_layout = QHBoxLayout()

        self.btn_prev = QPushButton("上一题")
        self.btn_prev.clicked.connect(self.prev_question)

        # 练习模式专用：确认答案
        self.btn_check_answer = QPushButton("确认答案 (练习模式专用)")
        self.btn_check_answer.setVisible(False)
        self.btn_check_answer.clicked.connect(self.check_and_show_answer)
        self.btn_check_answer.setStyleSheet("background-color: #FF9800; color: white; padding: 5px; font-weight: bold;")

        # 下一题按钮
        self.btn_next = QPushButton("下一题")
        self.btn_next.clicked.connect(self.next_question)

        # 考试专用提交按钮
        self.btn_submit_exam = QPushButton("提交试卷")
        self.btn_submit_exam.clicked.connect(self.submit_exam)
        self.btn_submit_exam.setStyleSheet("background-color: #f44336; color: white; padding: 5px; font-weight: bold;")
        self.btn_submit_exam.setVisible(False)

        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_check_answer)
        nav_layout.addWidget(self.btn_next)
        nav_layout.addWidget(self.btn_submit_exam)
        nav_layout.addStretch()

        exam_layout.addLayout(nav_layout)
        main_layout.addWidget(self.exam_widget)

        # --- 结果展示区 ---
        self.result_widget = QWidget()
        self.result_widget.setVisible(False)
        result_layout = QVBoxLayout(self.result_widget)

        self.lbl_result_title = QLabel("考试结果")
        self.lbl_result_title.setFont(QFont("Arial", 16, QFont.Bold))
        self.lbl_result_title.setAlignment(Qt.AlignCenter)

        self.lbl_score = QLabel()
        self.lbl_score.setFont(QFont("Arial", 14))
        self.lbl_score.setAlignment(Qt.AlignCenter)

        self.lbl_detail = QTextBrowser()
        self.lbl_detail.setFont(QFont("Microsoft YaHei", 10))

        result_layout.addWidget(self.lbl_result_title)
        result_layout.addWidget(self.lbl_score)
        result_layout.addWidget(self.lbl_detail)

        main_layout.addWidget(self.result_widget)

    def set_mode(self, mode):
        """切换考试模式"""
        self.exam_mode = mode
        self.lbl_status.setText(f"当前模式: {self.exam_mode} | 题库: {len(self.questions_data)}题")

    def export_template(self):
        """导出标准Excel模板"""
        file_name, _ = QFileDialog.getSaveFileName(self, "保存模板", "PMP_题库模板_含解析版.xlsx",
                                                   "Excel Files (*.xlsx)")
        if not file_name:
            return

        try:
            # 新增 explanation 列
            template_data = {
                'id': [1, 2],
                'question_en': [
                    "Example Q1: Single choice",
                    "Example Q2: Multi choice"
                ],
                'question_cn': [
                    "示例问题1：单选题",
                    "示例问题2：多选题"
                ],
                'options_cn': [
                    "A. 选项一\nB. 选项二\nC. 选项三\nD. 选项四",
                    "A. 选项一\nB. 选项二\nC. 选项三\nD. 选项四"
                ],
                'answer': ['B', 'AC'],
                'explanation': [
                    "解析1：因为A选项不符合PMBOK指南中关于...的规定。",
                    "解析2：敏捷宣言强调个体和互动高于流程和工具，因此B和C正确。"
                ]
            }

            df = pd.DataFrame(template_data)
            df.to_excel(file_name, index=False, engine='openpyxl')

            QMessageBox.information(self, "成功",
                                    f"模板已导出至:\n{file_name}\n\n提示：\n1. 答案列请填写字母，如 'B' (单选) 或 'AC' (多选)。\n2. 解析列请填写详细的文字解析，支持换行。")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败: \n{str(e)}")

    def load_default_questions(self):
        """加载内置的示例题目"""
        sample_data = [
            {
                "id": 1,
                "question_en": "Which of the following is a single choice question?",
                "question_cn": "以下哪一个是单选题？",
                "options_cn": [
                    "A. 这是一个单选题",
                    "B. 这是一个多选题",
                    "C. 这是干扰项",
                    "D. 这也是干扰项"
                ],
                "answer": "A",
                "explanation": "解析：题目明确指出是单选题，因此只能选一个选项。A选项符合题意。"
            },
            {
                "id": 2,
                "question_en": "What are the main benefits of Agile? (Multi-select)",
                "question_cn": "敏捷的主要优势有哪些？(多选)",
                "options_cn": [
                    "A. 快速交付价值",
                    "B. 适应变化",
                    "C. 严格的文档控制",
                    "D. 客户参与"
                ],
                "answer": "ABD",
                "explanation": "解析：敏捷的核心价值包括快速交付、适应变化和客户参与。严格的文档控制通常是传统瀑布模型的特点，而非敏捷的主要优势。"
            },
            {
                "id": 3,
                "question_en": "Which documents are typically created during the Planning Process Group?",
                "question_cn": "哪些文件通常是在规划过程组中创建的？",
                "options_cn": [
                    "A. 项目章程",
                    "B. 项目管理计划",
                    "C. 需求文件",
                    "D. 风险登记册"
                ],
                "answer": "BCD",
                "explanation": "解析：项目章程是在启动过程组制定的。项目管理计划、需求文件和风险登记册都是在规划过程组中创建的。"
            },
            {
                "id": 4,
                "question_en": "Who is primarily responsible for the success of a project?",
                "question_cn": "谁对项目的成功负主要责任？",
                "options_cn": [
                    "A. 项目经理",
                    "B. 发起人",
                    "C. 项目团队",
                    "D. 客户"
                ],
                "answer": "A",
                "explanation": "解析：虽然发起人对项目资金负责，客户验收产品，但项目经理对项目整体的成功负有主要责任。"
            },
            {
                "id": 5,
                "question_en": "Which of the following is NOT a characteristic of a project?",
                "question_cn": "以下哪项不是项目的特征？",
                "options_cn": [
                    "A. 临时性",
                    "B. 渐进明细",
                    "C. 重复性",
                    "D. 创造独特的产品/服务/成果"
                ],
                "answer": "C",
                "explanation": "解析：项目是临时性的、渐进明细的，并创造独特的产品。重复性通常是运营（Operations）的特征，而不是项目的特征。"
            }
        ]
        self.questions_data = sample_data
        self.lbl_status.setText(f"状态: 已加载内置案例 | 题目: {len(self.questions_data)}")
        self.reset_exam_state()
        QMessageBox.information(self, "提示", f"已加载 {len(self.questions_data)} 道内置案例题（含解析）。")

    def import_questions(self):
        """导入Excel题库"""
        file_name, _ = QFileDialog.getOpenFileName(self, "选择Excel题库", "", "Excel Files (*.xlsx)")
        if not file_name:
            return

        try:
            df = pd.read_excel(file_name)
            if df.empty:
                raise ValueError("Excel文件为空")

            # 检查必要列
            required_cols = ['question_en', 'options_cn', 'answer']
            for col in required_cols:
                if col not in df.columns:
                    raise ValueError(f"Excel文件中缺少必要列: {col}")

            df.dropna(subset=['question_en'], inplace=True)

            if df.empty:
                raise ValueError("未找到包含 question_en 的有效题目")

            self.questions_data = []
            for index, row in df.iterrows():
                q_en = str(row['question_en']) if pd.notna(row['question_en']) else ""
                q_cn = str(row['question_cn']) if pd.notna(row['question_cn']) else ""

                opts_raw = row.get('options_cn', "")
                options_list = []

                if pd.notna(opts_raw):
                    if isinstance(opts_raw, str):
                        parts = opts_raw.split('\n')
                        parts = [p.strip() for p in parts if p.strip()]
                        options_list = parts
                    else:
                        options_list = [""]
                else:
                    options_list = [""]

                answer_raw = str(row['answer']).strip() if pd.notna(row['answer']) else ""
                clean_answer = "".join([c.upper() for c in answer_raw if c.isalpha()])

                # 获取解析，如果没有则默认为空
                explanation_raw = row.get('explanation', "")
                explanation = str(explanation_raw).strip() if pd.notna(explanation_raw) else ""

                self.questions_data.append({
                    "id": row.get('id', index + 1),
                    "question_en": q_en,
                    "question_cn": q_cn,
                    "options_cn": options_list,
                    "answer": clean_answer,
                    "explanation": explanation
                })

            if not self.questions_data:
                raise ValueError("未找到有效题目")

            QMessageBox.information(self, "成功", f"成功导入 {len(self.questions_data)} 道题目（含解析）。")
            self.lbl_status.setText(f"状态: 题库已导入 | 题目: {len(self.questions_data)}")
            self.reset_exam_state()

        except Exception as e:
            QMessageBox.critical(self, "错误", f"导入失败: \n{str(e)}")

    def reset_exam_state(self):
        """重置考试相关状态"""
        self.current_question_index = 0
        self.user_answers = {}
        self.score = 0
        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(False)
        self.btn_submit.setEnabled(False)
        self.btn_start.setEnabled(True)

        # 关键修复：重置UI状态
        self.lbl_feedback.setVisible(False)
        self.lbl_feedback.setText("")
        self.lbl_explanation.setVisible(False)
        self.lbl_explanation.setText("")
        self.lbl_question_type.setText("")
        self.btn_check_answer.setVisible(False)
        self.btn_submit_exam.setVisible(False)

        # 重置所有选项按钮
        for btn in self.options_buttons:
            btn.setEnabled(True)
            btn.setStyleSheet("")
            btn.setVisible(False)

    def start_exam(self):
        """开始考试/练习"""
        if not self.questions_data:
            QMessageBox.warning(self, "警告", "请先导入题库或加载内置题库！")
            return

        # 根据模式决定题目数量
        if self.exam_mode == "practice":
            self.questions_data = list(self.questions_data)
            random.shuffle(self.questions_data)
            total_questions = len(self.questions_data)
        else:
            if len(self.questions_data) > 180:
                self.questions_data = random.sample(self.questions_data, 180)
            else:
                self.questions_data = list(self.questions_data)
                random.shuffle(self.questions_data)
            total_questions = len(self.questions_data)

        self.current_question_index = 0
        self.user_answers = {}
        self.score = 0

        self.start_time = datetime.datetime.now()
        self.elapsed_seconds = 0
        self.update_timer_display()

        self.timer.start(1000)

        self.exam_widget.setVisible(True)
        self.result_widget.setVisible(False)
        self.btn_submit.setEnabled(True)

        # 禁用其他按钮
        self.btn_load.setEnabled(False)
        self.btn_start.setEnabled(False)
        self.btn_export_template.setEnabled(False)
        self.btn_load_builtin.setEnabled(False)

        mode_text = "练习模式" if self.exam_mode == "practice" else "考试模式"
        self.lbl_status.setText(f"状态: {mode_text}中... | 题目: 1/{total_questions}")

        self.load_question()

    def load_question(self):
        """加载当前题目"""
        if not self.questions_data:
            return

        q = self.questions_data[self.current_question_index]
        total_questions = len(self.questions_data)
        is_last_question = (self.current_question_index == total_questions - 1)

        # 判断题型
        is_multi = len(q['answer']) > 1
        type_label = "【多选题】" if is_multi else "【单选题】"
        self.lbl_question_type.setText(type_label)

        # 显示题目
        title = f"第 {self.current_question_index + 1} 题"
        text = f"<b>{title}</b><br><br>"
        text += f"<b>English:</b><br>{q['question_en']}<br><br>"
        text += f"<b>中文:</b><br>{q['question_cn']}"

        self.lbl_question_text.setHtml(text)

        # 显示所有选项
        num_opts = len(q['options_cn'])
        for i, btn in enumerate(self.options_buttons):
            if i < num_opts:
                opt_text = q['options_cn'][i]
                btn.setText(opt_text)
                btn.setVisible(True)
                btn.setChecked(False)
                btn.setStyleSheet("")
                btn.setEnabled(True)
            else:
                btn.setVisible(False)

        # --- 核心逻辑：根据模式严格控制反馈显示 ---
        # 每次加载新题目，先隐藏解析和反馈，除非是回顾已答题目

        if self.exam_mode == "practice":
            self.btn_check_answer.setVisible(True)

            if self.current_question_index in self.user_answers:
                is_answered = not self.options_buttons[0].isEnabled()
                if is_answered:
                    user_ans_list = self.user_answers[self.current_question_index]
                    self.show_feedback(user_ans_list)
                else:
                    self.lbl_feedback.setVisible(False)
                    self.lbl_explanation.setVisible(False)
                    self.lbl_feedback.setText("")
                    self.lbl_explanation.setText("")
            else:
                self.lbl_feedback.setVisible(False)
                self.lbl_explanation.setVisible(False)
                self.lbl_feedback.setText("")
                self.lbl_explanation.setText("")
        else:
            self.btn_check_answer.setVisible(False)
            self.lbl_feedback.setVisible(False)
            self.lbl_explanation.setVisible(False)
            self.lbl_feedback.setText("")
            self.lbl_explanation.setText("")

        # 恢复之前的选择
        if self.current_question_index in self.user_answers:
            selected_answers = self.user_answers[self.current_question_index]
            for btn in self.options_buttons:
                if btn.isVisible():
                    current_text = btn.text().strip()
                    first_char = current_text[0].upper() if current_text and current_text[0].isalpha() else ""
                    if first_char in selected_answers:
                        btn.setChecked(True)

        # --- 新增：底部导航按钮动态显示逻辑 ---
        self.btn_prev.setEnabled(self.current_question_index > 0)

        if is_last_question:
            self.btn_next.setVisible(False)
            self.btn_submit_exam.setVisible(True)
        else:
            self.btn_next.setVisible(True)
            self.btn_submit_exam.setVisible(False)

        # 更新状态栏
        self.lbl_status.setText(
            f"状态: {self.exam_mode}中... | 题目: {self.current_question_index + 1}/{total_questions}")

    def on_option_clicked(self):
        """选项点击事件"""
        pass

    def check_and_show_answer(self):
        """练习模式专用：确认当前答案并显示解析"""
        self.save_current_answer()
        q = self.questions_data[self.current_question_index]
        user_ans_list = self.user_answers.get(self.current_question_index, [])

        # 显示对错
        self.show_feedback(user_ans_list)

        # --- 新增：显示解析 ---
        if q.get('explanation'):
            self.lbl_explanation.setText(f"<b>解析：</b><br>{q['explanation']}")
            self.lbl_explanation.setVisible(True)
        else:
            self.lbl_explanation.setText("暂无解析")
            self.lbl_explanation.setVisible(True)

        # 禁用选项
        for btn in self.options_buttons:
            if btn.isVisible():
                btn.setEnabled(False)

        self.btn_check_answer.setVisible(False)

    def show_feedback(self, user_answers_list):
        """显示题目反馈"""
        q = self.questions_data[self.current_question_index]
        correct_ans_str = str(q['answer']).strip().upper()
        correct_ans_list = sorted(list(correct_ans_str))

        is_correct = (user_answers_list == correct_ans_list)

        self.lbl_feedback.setVisible(True)

        if is_correct:
            self.lbl_feedback.setText("✅ 回答正确！")
            self.lbl_feedback.setStyleSheet("color: green; background-color: #e8f5e9; border-color: #c8e6c9;")
        else:
            self.lbl_feedback.setText(f"❌ 回答错误。正确答案: {correct_ans_list}")
            self.lbl_feedback.setStyleSheet("color: red; background-color: #ffebee; border-color: #ffcdd2;")

    def next_question(self):
        """下一题"""
        # 如果是练习模式，且当前题未判分，先触发判分
        if self.exam_mode == "practice":
            is_answered = not self.options_buttons[0].isEnabled()
            if not is_answered:
                self.check_and_show_answer()

        if self.current_question_index < len(self.questions_data) - 1:
            self.save_current_answer()
            self.current_question_index += 1
            self.load_question()

    def prev_question(self):
        """上一题"""
        self.save_current_answer()
        if self.current_question_index > 0:
            self.current_question_index -= 1
            self.load_question()

    def save_current_answer(self):
        """保存当前题目的选择"""
        selected_answers = []
        is_multi = len(self.questions_data[self.current_question_index]['answer']) > 1

        for btn in self.options_buttons:
            if btn.isVisible() and btn.isChecked():
                text = btn.text().strip()
                if text:
                    first_char = text[0].upper()
                    if first_char.isalpha():
                        selected_answers.append(first_char)

        if is_multi:
            selected_answers.sort()
        else:
            if len(selected_answers) > 1:
                selected_answers = [selected_answers[0]]
            selected_answers.sort()

        if selected_answers:
            self.user_answers[self.current_question_index] = selected_answers
        else:
            if self.current_question_index in self.user_answers:
                del self.user_answers[self.current_question_index]

    def update_timer_display(self):
        """更新计时器显示"""
        if self.start_time:
            current_time = datetime.datetime.now()
            delta = current_time - self.start_time
            self.elapsed_seconds = int(delta.total_seconds())

        hours = self.elapsed_seconds // 3600
        minutes = (self.elapsed_seconds % 3600) // 60
        seconds = self.elapsed_seconds % 60
        self.lbl_timer.setText(f"耗时: {hours:02d}:{minutes:02d}:{seconds:02d}")

    def submit_exam(self):
        """提交试卷"""
        self.timer.stop()
        self.update_timer_display()
        self.save_current_answer()

        correct_count = 0
        # 标题居中加粗
        detail_html = "<h3 style='text-align:center; color:#333; margin-bottom:30px; border-bottom: 4px solid #2196F3; padding-bottom:10px;'>最终答题详情与解析</h3>"

        for i, q in enumerate(self.questions_data):
            user_ans_list = self.user_answers.get(i, [])
            correct_ans_str = str(q['answer']).strip().upper()
            correct_ans_list = sorted(list(correct_ans_str))

            is_correct = (user_ans_list == correct_ans_list)

            if is_correct:
                correct_count += 1
                color = "green"
                status = "正确"
            else:
                color = "red"
                status = "错误"

            user_selected_texts = []
            for ans_char in user_ans_list:
                for opt in q['options_cn']:
                    if opt.strip().startswith(ans_char):
                        user_selected_texts.append(opt.strip())
                        break

            user_text_display = " | ".join(user_selected_texts) if user_selected_texts else "未作答"

            all_options_html = "<ul style='margin: 5px 0; padding-left: 20px;'>"
            for opt in q['options_cn']:
                opt_char = opt.strip()[0].upper()
                is_correct_opt = opt_char in correct_ans_list
                is_user_selected = opt_char in user_ans_list

                style = ""
                if is_correct_opt:
                    style = "color: green; font-weight: bold;"
                elif is_user_selected:
                    style = "color: red; text-decoration: line-through;"
                else:
                    style = "color: #666;"

                all_options_html += f"<li style='{style}'>{opt}</li>"
            all_options_html += "</ul>"

            q_cn_display = q['question_cn'].replace('\n', '<br>')
            q_en_display = q['question_en'].replace('\n', '<br>')

            # --- 新增：显示解析 ---
            explanation_html = ""
            if q.get('explanation'):
                explanation_html = f"""
                <div style="margin-top: 15px; padding: 12px; background-color: #e8f5e9; border-left: 5px solid #4CAF50; border-radius: 4px;">
                    <b style="color: #2E7D32;">💡 解析：</b><br>
                    <span style="color: #333;">{q['explanation'].replace(chr(10), '<br>')}</span>
                </div>
                """
            else:
                explanation_html = "<div style='margin-top:15px; color:#999; font-style:italic;'>暂无解析</div>"

            # --- 优化：使用明显的横线分隔每一道题 ---
            # 1. 顶部题号栏：深色背景，白色文字，非常醒目
            # 2. 内容区：普通白底
            # 3. 底部：3px 深的灰色实线，间距 30px

            detail_html += f"""
            <div style="margin-bottom: 30px;">
                <!-- 题号标题栏 -->
                <div style="
                    background-color: #37474F; 
                    color: white; 
                    padding: 8px 15px; 
                    border-radius: 4px 4px 0 0; 
                    font-size: 16px; 
                    font-weight: bold;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                ">
                    <span>第 {i + 1} 题</span>
                    <span style="font-size: 14px; background-color: rgba(255,255,255,0.2); padding: 2px 8px; border-radius: 3px;">{status}</span>
                </div>

                <!-- 内容区域 -->
                <div style="
                    background-color: #ffffff; 
                    border: 1px solid #e0e0e0; 
                    border-top: none; 
                    border-radius: 0 0 4px 4px; 
                    padding: 20px;
                ">
                    <div style="margin-bottom: 15px; color: #333; line-height: 1.6;">
                        <b style="color: #1565C0;">English:</b> {q_en_display}<br>
                        <b style="color: #1565C0;">中文:</b> {q_cn_display}
                    </div>

                    <div style="background-color: #fafafa; padding: 12px; border-radius: 5px; border: 1px solid #eee;">
                        <small>
                        <div style="margin-bottom: 8px; display: flex; align-items: center;">
                            <span style="margin-right: 10px; color: #666;">你的答案:</span> 
                            <span style="color:{color}; font-weight:bold; font-size: 14px; margin-right: 10px;">{user_ans_list}</span> 
                            <span style="color: #666;">({user_text_display})</span>
                        </div>
                        <div style="margin-bottom: 8px; display: flex; align-items: center;">
                            <span style="margin-right: 10px; color: #666;">正确答案:</span> 
                            <span style="color:green; font-weight:bold; font-size: 14px;">{correct_ans_list}</span>
                        </div>
                        <hr style="border: 0; border-top: 1px solid #ddd; margin: 10px 0;">
                        <small>所有选项:</small>
                        {all_options_html}
                        </small>
                    </div>

                    {explanation_html}
                </div>

                <!-- 明显的底部分隔线 -->
                <hr style="
                    border: 0; 
                    border-top: 3px solid #BDBDBD; 
                    margin-top: 25px; 
                    margin-bottom: 0;
                ">
            </div>
            """

        total = len(self.questions_data)
        percentage = (correct_count / total * 100) if total > 0 else 0

        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(True)

        self.btn_submit.setEnabled(False)
        self.btn_load.setEnabled(True)
        self.btn_start.setEnabled(True)
        self.btn_export_template.setEnabled(True)
        self.btn_load_builtin.setEnabled(True)
        self.rb_exam.setEnabled(True)
        self.rb_practice.setEnabled(True)

        self.lbl_score.setText(
            f"得分: {correct_count} / {total} ({percentage:.1f}%)<br>总耗时: {self.elapsed_seconds} 秒")

        reset_html = "<br><br><button onclick='QMetaObject.invokeMethod(window, \"resetAfterExam\")' style='padding: 10px 20px; font-size: 14px; background-color: #2196F3; color: white; border: none; border-radius: 4px; cursor: pointer;'>重新考试</button>"
        self.lbl_detail.setHtml(detail_html + reset_html)

        mode_msg = "考试" if self.exam_mode == "exam" else "练习"
        QMessageBox.information(self, f"{mode_msg}结束",
                                f"{mode_msg}结束！\n正确数: {correct_count}\n总分: {percentage:.1f}%\n总耗时: {self.elapsed_seconds} 秒")

    def resetAfterExam(self):
        """从结果页重置回初始状态"""
        self.result_widget.setVisible(False)
        self.load_default_questions()
        QMessageBox.information(self, "提示", "请检查上方题库状态，点击'开始考试'重新进行。")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 10))
    window = PMPExamApp()
    window.show()
    sys.exit(app.exec_())