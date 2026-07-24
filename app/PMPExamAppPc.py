import sys
import os
import json
import random
import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                             QFileDialog, QMessageBox, QGroupBox, QCheckBox,
                             QRadioButton, QButtonGroup)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPalette, QBrush, QPixmap


def get_resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class PMPExamApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PMP 模拟考试系统")
        self.setGeometry(100, 100, 1000, 950)

        # 数据变量
        self.questions_data = []
        self.current_question_index = 0
        self.score = 0
        self.user_answers = {}
        self.exam_mode = "exam"

        # 计时器
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_timer_display)
        self.start_time = None
        self.elapsed_seconds = 0

        # 1. 先初始化 UI
        self.init_ui()

        # 2. 再加载数据
        self.load_questions_from_json()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # ==========================================
        # 【新增】设置背景图片
        # ==========================================
        self.set_background_image()
        # ==========================================

        # --- 顶部工具栏 ---
        top_layout = QHBoxLayout()

        # 模式选择
        self.mode_group = QButtonGroup()
        self.rb_exam = QRadioButton("考试模式")
        self.rb_practice = QRadioButton("练习模式")
        self.rb_exam.setChecked(True)
        self.mode_group.addButton(self.rb_exam, 0)
        self.mode_group.addButton(self.rb_practice, 1)

        # 给单选按钮加一点样式，使其在背景图上更清晰
        self.rb_exam.setStyleSheet("color: white; font-weight: bold;")
        self.rb_practice.setStyleSheet("color: white; font-weight: bold;")

        self.rb_exam.clicked.connect(lambda: self.set_mode("exam"))
        self.rb_practice.clicked.connect(lambda: self.set_mode("practice"))

        top_layout.addWidget(self.rb_exam)
        top_layout.addWidget(self.rb_practice)
        top_layout.addStretch()

        # 按钮
        self.btn_load_builtin = QPushButton("加载内置题库")
        self.btn_load_builtin.clicked.connect(self.load_questions_from_json)
        self.btn_load_builtin.setStyleSheet("""
            QPushButton {
                background-color: #9C27B0; 
                color: white; 
                padding: 5px 15px; 
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #7B1FA2; }
        """)

        self.btn_start = QPushButton("开始考试")
        self.btn_start.clicked.connect(self.start_exam)
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #2196F3; 
                color: white; 
                padding: 5px 15px; 
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #1976D2; }
        """)

        self.btn_submit = QPushButton("提交试卷")
        self.btn_submit.clicked.connect(self.submit_exam)
        self.btn_submit.setStyleSheet("""
            QPushButton {
                background-color: #f44336; 
                color: white; 
                padding: 5px 15px; 
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #d32f2f; }
        """)
        self.btn_submit.setEnabled(False)

        # 标签
        self.lbl_status = QLabel("状态: 就绪")
        self.lbl_status.setFont(QFont("Arial", 10))
        self.lbl_status.setStyleSheet("color: white; font-weight: bold;")  # 白色文字在背景上更清晰

        self.lbl_timer = QLabel("耗时: 00:00:00")
        self.lbl_timer.setFont(QFont("Arial", 10, QFont.Bold))
        self.lbl_timer.setAlignment(Qt.AlignRight)
        self.lbl_timer.setStyleSheet("color: white; font-weight: bold;")  # 白色文字

        top_layout.addWidget(self.btn_load_builtin)
        top_layout.addWidget(self.btn_start)
        top_layout.addWidget(self.btn_submit)
        top_layout.addWidget(self.lbl_timer, stretch=1)
        top_layout.addWidget(self.lbl_status)

        main_layout.addLayout(top_layout)

        # --- 考试区域 ---
        self.exam_widget = QWidget()
        self.exam_widget.setVisible(False)
        # 【关键】给考试区域加白色半透明背景，防止内容看不清
        self.exam_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.95); /* 95%不透明的白色 */
                border-radius: 10px;
                margin: 10px;
            }
        """)

        exam_layout = QVBoxLayout(self.exam_widget)

        # 题目组
        self.q_group = QGroupBox("题目内容")
        q_layout = QVBoxLayout()

        self.lbl_question_type = QLabel("")
        self.lbl_question_type.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.lbl_question_type.setStyleSheet("color: #666; margin-bottom: 5px;")

        self.lbl_question_text = QTextBrowser()
        self.lbl_question_text.setFont(QFont("Microsoft YaHei", 12))
        self.lbl_question_text.setStyleSheet("background-color: transparent; border: none;")  # 透明背景

        # 反馈与解析
        self.lbl_feedback = QLabel("")
        self.lbl_feedback.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.lbl_feedback.setAlignment(Qt.AlignCenter)
        self.lbl_feedback.setVisible(False)

        self.lbl_explanation = QLabel("")
        self.lbl_explanation.setFont(QFont("Microsoft YaHei", 10))
        self.lbl_explanation.setWordWrap(True)
        self.lbl_explanation.setVisible(False)
        self.lbl_explanation.setStyleSheet(
            "background-color: #e3f2fd; padding: 10px; border-left: 5px solid #2196F3; border-radius: 5px;")

        q_layout.addWidget(self.lbl_question_type)
        q_layout.addWidget(self.lbl_question_text)
        q_layout.addWidget(self.lbl_feedback)
        q_layout.addWidget(self.lbl_explanation)

        self.q_group.setLayout(q_layout)
        # 【关键】QGroupBox 也需要白色背景
        self.q_group.setStyleSheet("""
            QGroupBox {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        exam_layout.addWidget(self.q_group)

        # 选项组
        self.options_group = QGroupBox("选项")
        options_layout = QVBoxLayout()
        self.options_buttons = []
        for i in range(10):
            checkbox = QCheckBox()
            checkbox.setFont(QFont("Microsoft YaHei", 11))
            checkbox.setStyleSheet("color: #333;")  # 黑色文字
            checkbox.clicked.connect(self.on_option_clicked)
            self.options_buttons.append(checkbox)
            options_layout.addWidget(checkbox)
        self.options_group.setLayout(options_layout)
        # 【关键】QGroupBox 也需要白色背景
        self.options_group.setStyleSheet("""
            QGroupBox {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        exam_layout.addWidget(self.options_group)

        # 导航按钮
        nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton("上一题")
        self.btn_prev.clicked.connect(self.prev_question)
        self.btn_prev.setStyleSheet(self.btn_style_template())

        self.btn_check_answer = QPushButton("确认答案")
        self.btn_check_answer.setVisible(False)
        self.btn_check_answer.clicked.connect(self.check_and_show_answer)
        self.btn_check_answer.setStyleSheet(self.btn_style_template())

        self.btn_next = QPushButton("下一题")
        self.btn_next.clicked.connect(self.next_question)
        self.btn_next.setStyleSheet(self.btn_style_template())

        self.btn_submit_exam = QPushButton("提交试卷")
        self.btn_submit_exam.clicked.connect(self.submit_exam)
        self.btn_submit_exam.setVisible(False)
        self.btn_submit_exam.setStyleSheet(self.btn_style_template_red())

        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_check_answer)
        nav_layout.addWidget(self.btn_next)
        nav_layout.addWidget(self.btn_submit_exam)
        exam_layout.addLayout(nav_layout)

        main_layout.addWidget(self.exam_widget)

        # 结果区域
        self.result_widget = QWidget()
        self.result_widget.setVisible(False)
        # 【关键】结果页也加白色背景
        self.result_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.98);
                border-radius: 10px;
                margin: 10px;
            }
        """)
        result_layout = QVBoxLayout(self.result_widget)
        self.lbl_result_title = QLabel("考试结果")
        self.lbl_result_title.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        self.lbl_result_title.setStyleSheet("color: #333; margin-bottom: 20px;")

        self.lbl_score = QLabel()
        self.lbl_score.setFont(QFont("Microsoft YaHei", 14))
        self.lbl_score.setStyleSheet("color: #333; margin-bottom: 10px;")

        self.lbl_detail = QTextBrowser()
        self.lbl_detail.setStyleSheet("background-color: white; border: 1px solid #eee; border-radius: 5px;")

        result_layout.addWidget(self.lbl_result_title)
        result_layout.addWidget(self.lbl_score)
        result_layout.addWidget(self.lbl_detail)
        main_layout.addWidget(self.result_widget)

    def btn_style_template(self):
        return """
            QPushButton {
                background-color: #E0E0E0; 
                color: #333; 
                padding: 5px 15px; 
                border-radius: 5px;
            }
            QPushButton:hover { background-color: #BDBDBD; }
        """

    def btn_style_template_red(self):
        return """
            QPushButton {
                background-color: #f44336; 
                color: white; 
                padding: 5px 15px; 
                border-radius: 5px;
            }
            QPushButton:hover { background-color: #d32f2f; }
        """

    def set_background_image(self):
        """设置主窗口背景图片"""
        # 1. 获取图片路径
        bg_path = get_resource_path("background.jpg")

        # 2. 检查图片是否存在
        if not os.path.exists(bg_path):
            print(f"警告: 找不到背景图片 {bg_path}，将使用默认背景。")
            # 如果找不到，可以设置一个默认颜色，或者不设置
            self.setStyleSheet("QMainWindow { background-color: #f0f0f0; }")
            return

        # 3. 设置 QSS 样式
        # 使用 border-image 可以拉伸图片充满整个窗口
        qss = f"""
            QMainWindow {{
                border-image: url({bg_path}) 0 0 0 0 stretch stretch;
                background-color: #f0f0f0; /* 图片加载失败时的备用色 */
            }}
        """
        self.setStyleSheet(qss)

    def set_mode(self, mode):
        self.exam_mode = mode
        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(f"当前模式: {mode} | 题库: {len(self.questions_data)}题")

    def load_questions_from_json(self):
        """从内置的 JSON 文件加载题库"""
        json_file_path = get_resource_path("questions.json")

        try:
            if not os.path.exists(json_file_path):
                print(f"警告: 找不到题库文件 {json_file_path}")
                self.questions_data = []
                if hasattr(self, 'lbl_status'):
                    self.lbl_status.setText("状态: 未找到题库文件")
                return

            with open(json_file_path, 'r', encoding='utf-8') as f:
                self.questions_data = json.load(f)

            if not self.questions_data:
                raise ValueError("题库文件为空")

            QMessageBox.information(self, "成功",
                                    f"内置题库加载成功！\n共 {len(self.questions_data)} 道题。")

            if hasattr(self, 'lbl_status'):
                self.lbl_status.setText(f"状态: 已加载内置题库 | 题目: {len(self.questions_data)}")

            self.reset_exam_state()

        except json.JSONDecodeError:
            QMessageBox.critical(self, "错误", "题库文件格式错误，请检查 JSON 格式。")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载题库失败: \n{str(e)}")

    def reset_exam_state(self):
        """重置考试相关状态"""
        self.current_question_index = 0
        self.user_answers = {}
        self.score = 0
        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(False)
        if hasattr(self, 'btn_submit'):
            self.btn_submit.setEnabled(False)
        if hasattr(self, 'btn_start'):
            self.btn_start.setEnabled(True)

        if hasattr(self, 'lbl_feedback'):
            self.lbl_feedback.setVisible(False)
            self.lbl_feedback.setText("")
        if hasattr(self, 'lbl_explanation'):
            self.lbl_explanation.setVisible(False)
            self.lbl_explanation.setText("")
        if hasattr(self, 'lbl_question_type'):
            self.lbl_question_type.setText("")
        if hasattr(self, 'btn_check_answer'):
            self.btn_check_answer.setVisible(False)
        if hasattr(self, 'btn_submit_exam'):
            self.btn_submit_exam.setVisible(False)

        if hasattr(self, 'options_buttons'):
            for btn in self.options_buttons:
                btn.setEnabled(True)
                btn.setStyleSheet("")  # 恢复默认样式
                btn.setVisible(False)

        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(f"状态: 就绪 | 题目: {len(self.questions_data)}")

    def start_exam(self):
        if not self.questions_data:
            QMessageBox.warning(self, "警告", "请先加载题库！")
            return

        if self.exam_mode == "practice":
            self.questions_data = list(self.questions_data)
            random.shuffle(self.questions_data)
        else:
            if len(self.questions_data) > 180:
                self.questions_data = random.sample(self.questions_data, 180)
            else:
                self.questions_data = list(self.questions_data)
                random.shuffle(self.questions_data)

        self.current_question_index = 0
        self.user_answers = {}
        self.score = 0
        self.start_time = datetime.datetime.now()
        self.elapsed_seconds = 0
        self.update_timer_display()
        self.timer.start(1000)

        self.exam_widget.setVisible(True)
        self.result_widget.setVisible(False)

        if hasattr(self, 'btn_submit'):
            self.btn_submit.setEnabled(True)
        if hasattr(self, 'btn_start'):
            self.btn_start.setEnabled(False)
        if hasattr(self, 'btn_load_builtin'):
            self.btn_load_builtin.setEnabled(False)

        mode_text = "练习模式" if self.exam_mode == "practice" else "考试模式"
        total = len(self.questions_data)
        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(f"状态: {mode_text}中... | 题目: 1/{total}")

        self.load_question()

    def load_question(self):
        if not self.questions_data:
            return
        q = self.questions_data[self.current_question_index]
        total_questions = len(self.questions_data)
        is_last_question = (self.current_question_index == total_questions - 1)
        is_multi = len(q['answer']) > 1
        type_label = "【多选题】" if is_multi else "【单选题】"

        if hasattr(self, 'lbl_question_type'):
            self.lbl_question_type.setText(type_label)

        title = f"第 {self.current_question_index + 1} 题"
        text = f"<b>{title}</b><br><br>"
        text += f"<b>English:</b><br>{q['question_en']}<br><br>"
        text += f"<b>中文:</b><br>{q['question_cn']}"

        if hasattr(self, 'lbl_question_text'):
            self.lbl_question_text.setHtml(text)

        num_opts = len(q['options_cn'])
        if hasattr(self, 'options_buttons'):
            for i, btn in enumerate(self.options_buttons):
                if i < num_opts:
                    opt_text = q['options_cn'][i]
                    btn.setText(opt_text)
                    btn.setVisible(True)
                    btn.setChecked(False)
                    btn.setStyleSheet("")  # 清除特定样式，使用默认黑色文字
                    btn.setEnabled(True)
                else:
                    btn.setVisible(False)

        if self.exam_mode == "practice":
            if hasattr(self, 'btn_check_answer'):
                self.btn_check_answer.setVisible(True)
            if self.current_question_index in self.user_answers:
                is_answered = not self.options_buttons[0].isEnabled()
                if is_answered and hasattr(self, 'lbl_feedback') and hasattr(self, 'lbl_explanation'):
                    self.show_feedback(self.user_answers[self.current_question_index])
                else:
                    self.lbl_feedback.setVisible(False)
                    self.lbl_explanation.setVisible(False)
                    self.lbl_feedback.setText("")
                    self.lbl_explanation.setText("")
            else:
                if hasattr(self, 'lbl_feedback') and hasattr(self, 'lbl_explanation'):
                    self.lbl_feedback.setVisible(False)
                    self.lbl_explanation.setVisible(False)
                    self.lbl_feedback.setText("")
                    self.lbl_explanation.setText("")
        else:
            if hasattr(self, 'btn_check_answer'):
                self.btn_check_answer.setVisible(False)
            if hasattr(self, 'lbl_feedback') and hasattr(self, 'lbl_explanation'):
                self.lbl_feedback.setVisible(False)
                self.lbl_explanation.setVisible(False)
                self.lbl_feedback.setText("")
                self.lbl_explanation.setText("")

        if self.current_question_index in self.user_answers:
            selected_answers = self.user_answers[self.current_question_index]
            if hasattr(self, 'options_buttons'):
                for btn in self.options_buttons:
                    if btn.isVisible():
                        current_text = btn.text().strip()
                        first_char = current_text[0].upper() if current_text and current_text[0].isalpha() else ""
                        if first_char in selected_answers:
                            btn.setChecked(True)

        if hasattr(self, 'btn_prev'):
            self.btn_prev.setEnabled(self.current_question_index > 0)
        if hasattr(self, 'btn_next') and hasattr(self, 'btn_submit_exam'):
            if is_last_question:
                self.btn_next.setVisible(False)
                self.btn_submit_exam.setVisible(True)
            else:
                self.btn_next.setVisible(True)
                self.btn_submit_exam.setVisible(False)

        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(
                f"状态: {self.exam_mode}中... | 题目: {self.current_question_index + 1}/{total_questions}")

    def on_option_clicked(self):
        pass

    def check_and_show_answer(self):
        self.save_current_answer()
        q = self.questions_data[self.current_question_index]
        user_ans_list = self.user_answers.get(self.current_question_index, [])
        self.show_feedback(user_ans_list)

        if hasattr(self, 'lbl_explanation'):
            if q.get('explanation'):
                self.lbl_explanation.setText(f"<b>解析：</b><br>{q['explanation']}")
                self.lbl_explanation.setVisible(True)
            else:
                self.lbl_explanation.setText("暂无解析")
                self.lbl_explanation.setVisible(True)

        if hasattr(self, 'options_buttons'):
            for btn in self.options_buttons:
                if btn.isVisible():
                    btn.setEnabled(False)
        if hasattr(self, 'btn_check_answer'):
            self.btn_check_answer.setVisible(False)

    def show_feedback(self, user_answers_list):
        q = self.questions_data[self.current_question_index]
        correct_ans_str = str(q['answer']).strip().upper()
        correct_ans_list = sorted(list(correct_ans_str))
        is_correct = (user_answers_list == correct_ans_list)

        if hasattr(self, 'lbl_feedback'):
            self.lbl_feedback.setVisible(True)
            if is_correct:
                self.lbl_feedback.setText("✅ 回答正确！")
                self.lbl_feedback.setStyleSheet("color: green; background-color: #e8f5e9; border-color: #c8e6c9;")
            else:
                self.lbl_feedback.setText(f"❌ 回答错误。正确答案: {correct_ans_list}")
                self.lbl_feedback.setStyleSheet("color: red; background-color: #ffebee; border-color: #ffcdd2;")

    def next_question(self):
        if self.exam_mode == "practice":
            is_answered = not self.options_buttons[0].isEnabled()
            if not is_answered:
                self.check_and_show_answer()
        if self.current_question_index < len(self.questions_data) - 1:
            self.save_current_answer()
            self.current_question_index += 1
            self.load_question()

    def prev_question(self):
        self.save_current_answer()
        if self.current_question_index > 0:
            self.current_question_index -= 1
            self.load_question()

    def save_current_answer(self):
        selected_answers = []
        is_multi = len(self.questions_data[self.current_question_index]['answer']) > 1
        if hasattr(self, 'options_buttons'):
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
        if self.start_time:
            current_time = datetime.datetime.now()
            delta = current_time - self.start_time
            self.elapsed_seconds = int(delta.total_seconds())
        hours = self.elapsed_seconds // 3600
        minutes = (self.elapsed_seconds % 3600) // 60
        seconds = self.elapsed_seconds % 60
        if hasattr(self, 'lbl_timer'):
            self.lbl_timer.setText(f"耗时: {hours:02d}:{minutes:02d}:{seconds:02d}")

    def submit_exam(self):
        self.timer.stop()
        self.update_timer_display()
        self.save_current_answer()
        correct_count = 0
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

            detail_html += f"""
            <div style="margin-bottom: 30px;">
                <div style="background-color: #37474F; color: white; padding: 8px 15px; border-radius: 4px 4px 0 0; font-size: 16px; font-weight:bold; display: flex; justify-content: space-between; align-items: center;">
                    <span>第 {i + 1} 题</span>
                    <span style="font-size: 14px; background-color: rgba(255,255,255,0.2); padding: 2px 8px; border-radius: 3px;">{status}</span>
                </div>
                <div style="background-color: #ffffff; border: 1px solid #e0e0e0; border-top: none; border-radius: 0 0 4px 4px; padding: 20px;">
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
                <hr style="border: 0; border-top: 3px solid #BDBDBD; margin-top: 25px; margin-bottom: 0;">
            </div>
            """

        total = len(self.questions_data)
        percentage = (correct_count / total * 100) if total > 0 else 0

        self.exam_widget.setVisible(False)
        self.result_widget.setVisible(True)

        if hasattr(self, 'btn_submit'):
            self.btn_submit.setEnabled(False)
        if hasattr(self, 'btn_start'):
            self.btn_start.setEnabled(True)
        if hasattr(self, 'btn_load_builtin'):
            self.btn_load_builtin.setEnabled(True)
        if hasattr(self, 'rb_exam'):
            self.rb_exam.setEnabled(True)
        if hasattr(self, 'rb_practice'):
            self.rb_practice.setEnabled(True)

        if hasattr(self, 'lbl_score'):
            self.lbl_score.setText(
                f"得分: {correct_count} / {total} ({percentage:.1f}%)<br>总耗时: {self.elapsed_seconds} 秒")

        reset_html = "<br><br><button onclick='QMetaObject.invokeMethod(window, \"resetAfterExam\")' style='padding: 10px 20px; font-size: 14px; background-color: #2196F3; color: white; border: none; border-radius: 4px; cursor: pointer;'>重新考试</button>"
        if hasattr(self, 'lbl_detail'):
            self.lbl_detail.setHtml(detail_html + reset_html)

        mode_msg = "考试" if self.exam_mode == "exam" else "练习"
        QMessageBox.information(self, f"{mode_msg}结束",
                                f"{mode_msg}结束！\n正确数: {correct_count}\n总分: {percentage:.1f}%\n总耗时: {self.elapsed_seconds} 秒")

    def resetAfterExam(self):
        self.result_widget.setVisible(False)
        self.load_questions_from_json()
        QMessageBox.information(self, "提示", "题库已重置，点击'开始考试'重新进行。")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 10))
    window = PMPExamApp()
    window.show()
    sys.exit(app.exec_())