import sys
import os
import random
import pandas as pd
import datetime
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.utils import get_color_from_hex
from kivy.metrics import dp
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.properties import ListProperty, StringProperty
from kivy.clock import Clock
import json

# 尝试导入 plyer 用于文件选择，如果失败则使用简单的对话框
try:
    from plyer import filechooser

    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False


class PMPExamScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.questions_data = []
        self.current_question_index = 0
        self.score = 0
        self.user_answers = {}
        self.exam_mode = "exam"
        self.start_time = None
        self.elapsed_seconds = 0
        self.timer_id = None

        # 初始化 UI
        self.build_ui()

    def build_ui(self):
        # 主布局
        main_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)

        # --- 顶部栏 ---
        top_bar = BoxLayout(orientation='horizontal', size_hint_y=0.1)

        self.lbl_mode = Label(text="模式: 考试", font_size='16sp', color=(0.1, 0.6, 0.9, 1))
        self.lbl_timer = Label(text="耗时: 00:00:00", font_size='16sp', color=(0.9, 0.2, 0.2, 1), halign='right')

        self.btn_load = Button(text="导入题库", size_hint_x=0.3, background_color=(0.3, 0.7, 0.3, 1))
        self.btn_load.bind(on_press=self.import_questions)

        self.btn_start = Button(text="开始考试", size_hint_x=0.3, background_color=(0.2, 0.5, 0.9, 1))
        self.btn_start.bind(on_press=self.start_exam)

        self.btn_exit = Button(text="退出", size_hint_x=0.3, background_color=(0.8, 0.2, 0.2, 1))
        self.btn_exit.bind(on_press=lambda x: App.get_running_app().stop())

        top_bar.add_widget(self.lbl_mode)
        top_bar.add_widget(self.btn_load)
        top_bar.add_widget(self.btn_start)
        top_bar.add_widget(self.btn_exit)

        main_layout.add_widget(top_bar)

        # --- 滚动区域 (题目内容) ---
        scroll_content = ScrollView()
        self.exam_container = BoxLayout(orientation='vertical', padding=10, spacing=10, size_hint_y=None)
        self.exam_container.bind(minimum_height=self.exam_container.setter('height'))

        # 题目文本
        self.lbl_question_type = Label(text="", font_size='18sp', bold=True, color=(0.5, 0.5, 0.5, 1), size_hint_y=0.1)
        self.lbl_question_text = Label(text="", font_size='16sp', color=(0.1, 0.1, 0.1, 1), size_hint_y=0.3,
                                       valign='middle')
        self.lbl_question_text.bind(texture_size=self.lbl_question_text.setter('size'))

        # 反馈区域
        self.lbl_feedback = Label(text="", font_size='20sp', bold=True, halign='center', color=(0.2, 0.6, 0.2, 1),
                                  size_hint_y=0.1, opacity=0)
        self.lbl_explanation = Label(text="", font_size='14sp', color=(0.1, 0.4, 0.8, 1), size_hint_y=0.2, valign='top')
        self.lbl_explanation.bind(texture_size=self.lbl_explanation.setter('size'))
        self.lbl_explanation.opacity = 0

        # 选项区域
        self.options_container = BoxLayout(orientation='vertical', spacing=5, size_hint_y=0.4)

        self.options_buttons = []
        for i in range(10):
            cb = CheckBox(size_hint_y=0.2, active=False)
            cb.bind(active=self.on_option_clicked)
            # 动态设置文本，初始为空
            cb.text = f"选项 {chr(65 + i)}"
            self.options_buttons.append(cb)
            self.options_container.add_widget(cb)

        # 导航栏
        nav_bar = BoxLayout(orientation='horizontal', size_hint_y=0.1, spacing=10)

        self.btn_prev = Button(text="上一题", background_color=(0.6, 0.6, 0.6, 1))
        self.btn_prev.bind(on_press=self.prev_question)

        self.btn_check = Button(text="确认答案", background_color=(1.0, 0.6, 0.0, 1))
        self.btn_check.bind(on_press=self.check_and_show_answer)
        self.btn_check.opacity = 0

        self.btn_next = Button(text="下一题", background_color=(0.6, 0.6, 0.6, 1))
        self.btn_next.bind(on_press=self.next_question)

        self.btn_submit = Button(text="提交试卷", background_color=(0.9, 0.2, 0.2, 1))
        self.btn_submit.bind(on_press=self.submit_exam)
        self.btn_submit.opacity = 0

        nav_bar.add_widget(self.btn_prev)
        nav_bar.add_widget(self.btn_check)
        nav_bar.add_widget(self.btn_next)
        nav_bar.add_widget(self.btn_submit)

        # 组装考试容器
        self.exam_container.add_widget(self.lbl_question_type)
        self.exam_container.add_widget(self.lbl_question_text)
        self.exam_container.add_widget(self.lbl_feedback)
        self.exam_container.add_widget(self.lbl_explanation)
        self.exam_container.add_widget(self.options_container)
        self.exam_container.add_widget(nav_bar)

        scroll_content.add_widget(self.exam_container)
        main_layout.add_widget(scroll_content)

        self.add_widget(main_layout)

    def on_option_clicked(self, instance, value):
        pass  # Kivy Checkbox 自动处理状态

    def import_questions(self, instance):
        if HAS_PLYER:
            filechooser.open_file(on_select=self.load_excel_file)
        else:
            # 如果没有 plyer，提示用户手动放置文件或使用简单的输入
            popup = Popup(title='提示', content=Label(text='请在 buildozer.spec 中安装 plyer 以使用文件选择器'),
                          size_hint=(0.8, 0.5))
            popup.open()

    def load_excel_file(self, filename):
        try:
            df = pd.read_excel(filename[0])
            if df.empty:
                raise ValueError("文件为空")

            self.questions_data = []
            for index, row in df.iterrows():
                q_en = str(row['question_en']) if pd.notna(row['question_en']) else ""
                q_cn = str(row['question_cn']) if pd.notna(row['question_cn']) else ""
                opts_raw = row.get('options_cn', "")
                options_list = []
                if pd.notna(opts_raw) and isinstance(opts_raw, str):
                    options_list = [p.strip() for p in opts_raw.split('\n') if p.strip()]
                else:
                    options_list = [f"选项 {chr(65 + i)}" for i in range(4)]

                answer_raw = str(row['answer']).strip() if pd.notna(row['answer']) else ""
                clean_answer = "".join([c.upper() for c in answer_raw if c.isalpha()])

                explanation = str(row.get('explanation', "")).strip() if pd.notna(row.get('explanation', "")) else ""

                self.questions_data.append({
                    "id": row.get('id', index + 1),
                    "question_en": q_en,
                    "question_cn": q_cn,
                    "options_cn": options_list,
                    "answer": clean_answer,
                    "explanation": explanation
                })

            self.show_popup("成功", f"成功导入 {len(self.questions_data)} 道题目")
            self.reset_state()
        except Exception as e:
            self.show_popup("错误", str(e))

    def reset_state(self):
        self.current_question_index = 0
        self.user_answers = {}
        self.score = 0
        self.lbl_feedback.opacity = 0
        self.lbl_explanation.opacity = 0
        self.lbl_feedback.text = ""
        self.lbl_explanation.text = ""
        self.btn_check.opacity = 0
        self.btn_submit.opacity = 0
        self.btn_prev.disabled = True
        self.btn_next.disabled = False
        self.lbl_mode.text = "模式: 就绪"
        self.lbl_timer.text = "耗时: 00:00:00"

        # 重置选项
        for btn in self.options_buttons:
            btn.active = False
            btn.text = ""
            btn.disabled = False
            btn.background_color = (0.9, 0.9, 0.9, 1)

    def start_exam(self, instance):
        if not self.questions_data:
            self.show_popup("警告", "请先导入题库！")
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

        # 启动计时器
        if self.timer_id:
            Clock.unschedule(self.timer_id)
        self.timer_id = Clock.schedule_interval(self.update_timer, 1)

        self.lbl_mode.text = f"模式: {self.exam_mode}"
        self.btn_start.disabled = True
        self.btn_load.disabled = True
        self.load_question()

    def update_timer(self, dt):
        if self.start_time:
            delta = datetime.datetime.now() - self.start_time
            self.elapsed_seconds = int(delta.total_seconds())
            h = self.elapsed_seconds // 3600
            m = (self.elapsed_seconds % 3600) // 60
            s = self.elapsed_seconds % 60
            self.lbl_timer.text = f"耗时: {h:02d}:{m:02d}:{s:02d}"

    def load_question(self):
        if not self.questions_data:
            return

        q = self.questions_data[self.current_question_index]
        total_questions = len(self.questions_data)
        is_last = (self.current_question_index == total_questions - 1)

        # 题型
        is_multi = len(q['answer']) > 1
        self.lbl_question_type.text = "【多选题】" if is_multi else "【单选题】"

        # 题目文本
        title = f"第 {self.current_question_index + 1} 题"
        self.lbl_question_text.text = f"{title}\n\nEN: {q['question_en']}\n\nCN: {q['question_cn']}"

        # 选项
        opts = q['options_cn']
        for i, btn in enumerate(self.options_buttons):
            if i < len(opts):
                btn.text = opts[i]
                btn.visible = True
                btn.disabled = False
                btn.background_color = (0.9, 0.9, 0.9, 1)
                if self.current_question_index in self.user_answers:
                    selected = self.user_answers[self.current_question_index]
                    # 检查是否选中
                    if btn.text.strip()[0].upper() in selected:
                        btn.active = True
                    else:
                        btn.active = False
            else:
                btn.text = ""
                btn.visible = False
                btn.active = False

        # 反馈重置
        self.lbl_feedback.opacity = 0
        self.lbl_explanation.opacity = 0

        # 模式控制
        if self.exam_mode == "practice":
            self.btn_check.opacity = 1
            self.btn_submit.opacity = 0
            # 如果已答过，显示反馈
            if self.current_question_index in self.user_answers:
                is_answered = self.options_buttons[0].disabled
                if is_answered:
                    self.show_feedback(self.user_answers[self.current_question_index])
        else:
            self.btn_check.opacity = 0
            self.btn_submit.opacity = 0 if not is_last else 1

        # 导航按钮状态
        self.btn_prev.disabled = (self.current_question_index == 0)
        self.btn_next.disabled = is_last

    def check_and_show_answer(self, instance):
        self.save_current_answer()
        q = self.questions_data[self.current_question_index]
        user_ans = self.user_answers.get(self.current_question_index, [])
        self.show_feedback(user_ans)

        # 显示解析
        if q.get('explanation'):
            self.lbl_explanation.text = f"💡 解析:\n{q['explanation']}"
            self.lbl_explanation.opacity = 1
        else:
            self.lbl_explanation.text = "暂无解析"
            self.lbl_explanation.opacity = 1

        # 禁用选项
        for btn in self.options_buttons:
            if btn.visible:
                btn.disabled = True
                # 根据对错变色
                correct_ans = sorted(list(q['answer'].upper()))
                first_char = btn.text.strip()[0].upper()
                if first_char in correct_ans:
                    btn.background_color = (0.7, 1.0, 0.7, 1)  # 绿色背景
                elif first_char in user_ans and first_char not in correct_ans:
                    btn.background_color = (1.0, 0.7, 0.7, 1)  # 红色背景
                else:
                    btn.background_color = (0.9, 0.9, 0.9, 1)

        self.btn_check.opacity = 0

    def show_feedback(self, user_answers_list):
        q = self.questions_data[self.current_question_index]
        correct_ans = sorted(list(q['answer'].upper()))
        is_correct = (user_answers_list == correct_ans)

        self.lbl_feedback.text = "✅ 正确！" if is_correct else f"❌ 错误。答案: {correct_ans}"
        self.lbl_feedback.color = (0.2, 0.6, 0.2, 1) if is_correct else (0.9, 0.2, 0.2, 1)
        self.lbl_feedback.opacity = 1

    def save_current_answer(self):
        selected = []
        is_multi = len(self.questions_data[self.current_question_index]['answer']) > 1
        for btn in self.options_buttons:
            if btn.visible and btn.active:
                char = btn.text.strip()[0].upper()
                if char.isalpha():
                    selected.append(char)

        if is_multi:
            selected.sort()
        else:
            if len(selected) > 1:
                selected = [selected[0]]
            selected.sort()

        if selected:
            self.user_answers[self.current_question_index] = selected
        elif self.current_question_index in self.user_answers:
            del self.user_answers[self.current_question_index]

    def next_question(self, instance):
        # 练习模式下，如果未确认，自动确认
        if self.exam_mode == "practice":
            is_answered = self.options_buttons[0].disabled
            if not is_answered:
                self.check_and_show_answer(instance)

        if self.current_question_index < len(self.questions_data) - 1:
            self.save_current_answer()
            self.current_question_index += 1
            self.load_question()

    def prev_question(self, instance):
        self.save_current_answer()
        if self.current_question_index > 0:
            self.current_question_index -= 1
            self.load_question()

    def submit_exam(self, instance):
        if self.timer_id:
            Clock.unschedule(self.timer_id)

        self.save_current_answer()

        correct_count = 0
        details = []

        for i, q in enumerate(self.questions_data):
            user_ans = self.user_answers.get(i, [])
            correct_ans = sorted(list(q['answer'].upper()))
            is_correct = (user_ans == correct_ans)

            if is_correct:
                correct_count += 1

            details.append({
                'index': i + 1,
                'q_cn': q['question_cn'],
                'user_ans': user_ans,
                'correct_ans': correct_ans,
                'is_correct': is_correct,
                'explanation': q.get('explanation', '无')
            })

        total = len(self.questions_data)
        percentage = (correct_count / total * 100) if total > 0 else 0

        # 构建结果界面
        result_layout = BoxLayout(orientation='vertical', padding=20, spacing=10)

        lbl_title = Label(text="考试结果", font_size='24sp', bold=True, color=(0.1, 0.1, 0.1, 1))
        lbl_score = Label(
            text=f"得分: {correct_count} / {total} ({percentage:.1f}%)\n总耗时: {self.elapsed_seconds} 秒",
            font_size='18sp', color=(0.2, 0.5, 0.9, 1), halign='center')

        detail_scroll = ScrollView()
        detail_layout = BoxLayout(orientation='vertical', size_hint_y=None, padding=10, spacing=10)
        detail_layout.bind(minimum_height=detail_layout.setter('height'))

        for d in details:
            item_box = BoxLayout(orientation='vertical', padding=10, spacing=5, size_hint_y=0.3)
            item_box.background_color = (0.95, 0.95, 0.95, 1)

            status_color = (0.2, 0.6, 0.2, 1) if d['is_correct'] else (0.9, 0.2, 0.2, 1)
            status_text = "正确" if d['is_correct'] else "错误"

            lbl_q = Label(text=f"第 {d['index']} 题: {d['q_cn'][:20]}...", font_size='14sp', color=(0.1, 0.1, 0.1, 1))
            lbl_res = Label(text=f"你的答案: {d['user_ans']} | 正确答案: {d['correct_ans']} | {status_text}",
                            font_size='14sp', color=status_color, bold=True)
            lbl_exp = Label(text=f"解析: {d['explanation']}", font_size='12sp', color=(0.3, 0.3, 0.3, 1), valign='top')
            lbl_exp.bind(texture_size=lbl_exp.setter('size'))

            item_box.add_widget(lbl_q)
            item_box.add_widget(lbl_res)
            item_box.add_widget(lbl_exp)
            detail_layout.add_widget(item_box)

        detail_scroll.add_widget(detail_layout)

        btn_back = Button(text="返回主界面", size_hint_y=0.1, background_color=(0.2, 0.5, 0.9, 1))
        btn_back.bind(on_press=lambda x: self.return_to_main())

        result_layout.add_widget(lbl_title)
        result_layout.add_widget(lbl_score)
        result_layout.add_widget(detail_scroll)
        result_layout.add_widget(btn_back)

        # 替换主界面内容
        self.clear_widgets()
        self.add_widget(result_layout)

    def return_to_main(self):
        # 重新加载主界面
        self.clear_widgets()
        self.build_ui()
        self.btn_start.disabled = False
        self.btn_load.disabled = False
        self.reset_state()

    def show_popup(self, title, message):
        content = Label(text=message, font_size='16sp')
        popup = Popup(title=title, content=content, size_hint=(0.8, 0.5))
        popup.open()


class PMPTutorialApp(App):
    def build(self):
        # 设置全屏
        Window.fullscreen = 'auto'
        # 设置默认字体
        from kivy.core.text import LabelBase
        try:
            LabelBase.register(name='YaHei', fn_regular='msyh.ttc')  # 如果系统有微软雅黑
            LabelBase.default_font = ['YaHei', '16']
        except:
            pass

        self.screen_manager = ScreenManager()
        self.exam_screen = PMPExamScreen(name='exam')
        self.screen_manager.add_widget(self.exam_screen)
        return self.screen_manager


if __name__ == '__main__':
    PMPTutorialApp().run()