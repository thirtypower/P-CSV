import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv
import io

class CsvEditor(tk.Tk):
    """
    ローカルで動作するCSV生成エディタのGUIアプリケーション。
    """
    def __init__(self):
        super().__init__()
        self.title("CSV生成エディタ (ローカル版)")
        self.geometry("800x600")

        # --- メニューバー ---
        menubar = tk.Menu(self)
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="囲み文字ルールについて", command=self.show_quoting_help)
        help_menu.add_command(label="このアプリについて", command=self.show_about)
        menubar.add_cascade(label="ヘルプ", menu=help_menu)
        self.config(menu=menubar)

        # --- スタイル設定 ---
        self.style = ttk.Style(self)
        # 列ヘッダーに境界線のような効果を追加して、列の区切りを明確にする
        self.style.configure("Treeview.Heading", font=('', 10, 'bold'), padding=3, relief="groove")
 
        # --- コントロールフレーム ---
        control_frame = ttk.Frame(self, padding="10")
        control_frame.pack(fill=tk.X)

        ttk.Label(control_frame, text="行数:").pack(side=tk.LEFT, padx=(0, 5))
        self.rows_var = tk.StringVar(value="5")
        self.rows_entry = ttk.Spinbox(control_frame, from_=1, to=999, textvariable=self.rows_var, width=5)
        self.rows_entry.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(control_frame, text="列数:").pack(side=tk.LEFT, padx=(0, 5))
        self.cols_var = tk.StringVar(value="3")
        self.cols_entry = ttk.Spinbox(control_frame, from_=1, to=999, textvariable=self.cols_var, width=5)
        self.cols_entry.pack(side=tk.LEFT, padx=(0, 10))

        self.header_var = tk.BooleanVar(value=True)
        self.header_check = ttk.Checkbutton(control_frame, text="ヘッダー行を含める", variable=self.header_var)
        self.header_check.pack(side=tk.LEFT, padx=(0, 10))

        self.generate_btn = ttk.Button(control_frame, text="テーブルを生成", command=self.generate_table)
        self.generate_btn.pack(side=tk.LEFT)

        # --- フォーマット設定フレーム ---
        format_frame = ttk.LabelFrame(self, text="CSVフォーマット設定", padding="10")
        format_frame.pack(fill=tk.X, padx=10, pady=5)

        # 区切り文字
        ttk.Label(format_frame, text="区切り文字:").pack(side=tk.LEFT, padx=(0, 5))
        self.delimiter_map = {'カンマ (,)': ',', 'タブ': '\t', 'セミコロン (;)': ';'}
        self.delimiter_var = tk.StringVar(value='カンマ (,)')
        delimiter_combo = ttk.Combobox(format_frame, textvariable=self.delimiter_var, values=list(self.delimiter_map.keys()), state="readonly", width=15)
        delimiter_combo.pack(side=tk.LEFT, padx=(0, 20))

        # 文字コード
        ttk.Label(format_frame, text="文字コード:").pack(side=tk.LEFT, padx=(0, 5))
        encodings = ['utf-8-sig', 'utf-8', 'shift_jis', 'cp932']
        self.encoding_var = tk.StringVar(value='utf-8-sig')
        encoding_combo = ttk.Combobox(format_frame, textvariable=self.encoding_var, values=encodings, state="readonly", width=15)
        encoding_combo.pack(side=tk.LEFT, padx=(0, 20))

        # 囲み文字ルール
        ttk.Label(format_frame, text="囲み文字ルール:").pack(side=tk.LEFT, padx=(0, 5))
        self.quoting_map = {'必要時のみ': csv.QUOTE_MINIMAL, 'すべて囲む': csv.QUOTE_ALL, '数値以外': csv.QUOTE_NONNUMERIC}
        self.quoting_var = tk.StringVar(value='必要時のみ')
        quoting_combo = ttk.Combobox(format_frame, textvariable=self.quoting_var, values=list(self.quoting_map.keys()), state="readonly", width=15)
        quoting_combo.pack(side=tk.LEFT)

        # --- テーブルフレーム (スクロール付き) ---
        table_container = ttk.Frame(self)
        table_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.v_scroll = ttk.Scrollbar(table_container, orient="vertical")
        self.h_scroll = ttk.Scrollbar(table_container, orient="horizontal")

        self.tree = ttk.Treeview(
            table_container,
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set,
            show="tree headings"
        )
        self.tree.tag_configure('header_row', font=('', 10, 'bold'), background='#f0f0f0')
        self.tree.tag_configure('oddrow', background='#fafafa') # 奇数行の背景色を定義

        self.v_scroll.config(command=self.tree.yview)
        self.h_scroll.config(command=self.tree.xview)

        self.v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # ダブルクリックでセルを編集するイベントをバインド
        self.tree.bind("<Button-1>", self._on_cell_click)

        # --- アクションフレーム ---
        action_frame = ttk.Frame(self, padding="10")
        action_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.load_btn = ttk.Button(action_frame, text="CSVを読み込む", command=self.load_csv)
        self.load_btn.pack(side=tk.LEFT)

        self.copy_btn = ttk.Button(action_frame, text="クリップボードにコピー", command=self.copy_to_clipboard, state="disabled")
        self.copy_btn.pack(side=tk.RIGHT, padx=(5, 0))

        self.save_btn = ttk.Button(action_frame, text="CSVとして保存", command=self.save_csv, state="disabled")
        self.save_btn.pack(side=tk.RIGHT)

        # 初期テーブル生成
        self.generate_table()

    def generate_table(self):
        try:
            rows = int(self.rows_var.get())
            cols = int(self.cols_var.get())
            has_header = self.header_var.get()
        except ValueError:
            messagebox.showerror("入力エラー", "行数と列数には数値を入力してください。")
            return

        # ダミーのデータ構造を作成
        data = []
        if has_header:
            header = [f"ヘッダー {j + 1}" for j in range(cols)]
            data.append(header)
        for i in range(rows):
            data.append([""] * cols)
        
        # テーブル描画メソッドを呼び出す
        self._setup_treeview(data, has_header)

    def _setup_treeview(self, data, has_header):
        """与えられたデータからTreeviewを生成・表示する。"""
        if not data:
            data = [[""]]  # 空でも最低1セルは表示

        # 既存のTreeviewをクリア
        self.tree.delete(*self.tree.get_children())

        num_cols = max(len(row) for row in data)
        col_ids = [str(i + 1) for i in range(num_cols)]
        self.tree["columns"] = col_ids

        # 行番号/ヘッダー識別子を表示する列
        self.tree.heading("#0", text="#")
        self.tree.column("#0", width=50, stretch=tk.NO, anchor="center")

        # 列ヘッダーは静的な列番号に
        for col_id in col_ids:
            self.tree.heading(col_id, text=col_id)
            self.tree.column(col_id, width=100, minwidth=50, stretch=tk.YES)

        # データとヘッダーをテーブルに挿入
        if has_header and data:
            header_row = (data[0] + [""] * num_cols)[:num_cols]
            self.tree.insert("", "end", text="H", values=header_row, tags=('header_row',))
            data_rows = data[1:]
        else:
            data_rows = data

        for i, row in enumerate(data_rows):
            # 列数が足りない行は空文字で埋める
            display_row = (row + [""] * num_cols)[:num_cols]
            tags = ('oddrow',) if i % 2 == 1 else ()
            self.tree.insert("", "end", text=str(i + 1), values=display_row, tags=tags)

        # UIの行数・列数・ヘッダーを更新
        num_data_rows = len(data_rows)
        self.rows_var.set(str(num_data_rows))
        self.cols_var.set(str(num_cols))
        self.header_var.set(has_header)

        self.save_btn.config(state="normal")
        self.copy_btn.config(state="normal")

    def _on_cell_click(self, event):
        """Treeviewのセルをクリックした際に編集を開始する"""
        if hasattr(self, '_edit_entry'):
            self._save_edit(None) # 既存の編集を保存

        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return

        item_id = self.tree.identify_row(event.y)
        column_specifier = self.tree.identify_column(event.x)

        if not item_id or not column_specifier or column_specifier == '#0':
            return

        try:
            col_index = int(column_specifier.replace('#', '')) - 1
            column_id = self.tree['columns'][col_index]
            self._start_editing_cell(item_id, column_id)
        except (ValueError, IndexError):
            return # クリック位置が不正な場合

    def _start_editing_cell(self, item_id, column_id):
        """指定されたセルの編集を開始する"""
        # 行番号の列(#0)は編集不可にする
        if not item_id or not column_id:
            return
        # 既存の編集を保存
        if hasattr(self, '_edit_entry'):
            self._save_edit(None)

        # セルの座標と大きさを取得
        x, y, width, height = self.tree.bbox(item_id, column_id)

        # 編集用Entryを作成
        self._edit_entry = ttk.Entry(self.tree, justify="left")

        # Entryに現在の値を設定
        cell_value = self.tree.set(item_id, column_id)
        self._edit_entry.insert(0, cell_value)

        # 編集内容を保存するための情報をウィジェットに保存
        self._edit_entry.item_id = item_id
        self._edit_entry.column_id = column_id

        # Entryを配置してフォーカスし、テキストを選択状態にする
        self._edit_entry.place(x=x, y=y, width=width, height=height)
        self._edit_entry.focus_force()
        self._edit_entry.select_range(0, 'end')

        # イベントをバインド
        self._edit_entry.bind("<FocusOut>", self._save_edit)
        self._edit_entry.bind("<Up>", lambda e: self._navigate_and_edit(e, 'up'))
        self._edit_entry.bind("<Down>", lambda e: self._navigate_and_edit(e, 'down'))
        self._edit_entry.bind("<Tab>", lambda e: self._navigate_and_edit(e, 'tab'))
        self._edit_entry.bind("<Shift-Tab>", lambda e: self._navigate_and_edit(e, 'shift_tab'))
        self._edit_entry.bind("<Return>", lambda e: self._navigate_and_edit(e, 'down'))
        self._edit_entry.bind("<Left>", lambda e: self._navigate_if_at_edge(e, 'left'))
        self._edit_entry.bind("<Right>", lambda e: self._navigate_if_at_edge(e, 'right'))

    def _navigate_if_at_edge(self, event, direction):
        """カーソルがEntryの端にある場合のみセルを移動する"""
        entry = event.widget
        text_len = len(entry.get())
        cursor_pos = entry.index(tk.INSERT)

        # 左矢印キーで、カーソルが先頭にある場合
        if direction == 'left' and cursor_pos == 0:
            self._navigate_and_edit(event, 'left')
            return "break" # デフォルトのカーソル移動をキャンセル

        # 右矢印キーで、カーソルが末尾にある場合
        elif direction == 'right' and cursor_pos == text_len:
            self._navigate_and_edit(event, 'right')
            return "break" # デフォルトのカーソル移動をキャンセル
        
        # 上記以外は、通常のカーソル移動を行う
        return

    def _navigate_and_edit(self, event, direction):
        """現在のセル編集を保存し、指定された方向に移動して新しい編集を開始する"""
        if not hasattr(self, '_edit_entry'):
            return "break"

        current_item = self._edit_entry.item_id
        current_col_id = self._edit_entry.column_id

        self._save_edit(event)

        all_cols = self.tree['columns']
        
        next_item = current_item
        next_col_id = current_col_id

        if direction in ('down', 'return'):
            next_item = self.tree.next(current_item)
        elif direction == 'up':
            next_item = self.tree.prev(current_item)
        elif direction in ('tab', 'shift_tab', 'left', 'right'):
            try:
                current_col_idx = list(all_cols).index(current_col_id)
                move = 0
                if direction in ('tab', 'right'):
                    move = 1
                elif direction in ('shift_tab', 'left'):
                    move = -1
                
                next_col_idx = current_col_idx + move

                if 0 <= next_col_idx < len(all_cols):
                    next_col_id = all_cols[next_col_idx]
                elif direction in ('tab', 'shift_tab'): # Tabキーの場合のみ行をまたぐ
                    next_item = self.tree.next(current_item) if move == 1 else self.tree.prev(current_item)
                    if next_item:
                        next_col_id = all_cols[0] if move == 1 else all_cols[-1]
                else:
                    # 矢印キーは行をまたがない
                    next_item = '' # 移動を停止
            except (ValueError, IndexError):
                next_item = '' # 移動失敗

        if next_item:
            self.tree.selection_set(next_item)
            self.tree.focus(next_item)
            self.tree.see(next_item) # 新しいセルが見えるようにスクロール
            self._start_editing_cell(next_item, next_col_id)

        return "break"

    def _save_edit(self, event):
        """編集用Entryの内容をTreeviewに保存し、Entryを破棄する"""
        if not hasattr(self, '_edit_entry'):
            return

        new_value = self._edit_entry.get()
        item_id = self._edit_entry.item_id
        column_id = self._edit_entry.column_id

        self.tree.set(item_id, column_id, new_value)

        self._edit_entry.destroy()
        del self._edit_entry

    def load_csv(self):
        """
        CSVファイルを読み込み、テーブルに表示する。
        """
        filepath = filedialog.askopenfilename(
            filetypes=[("CSVファイル", "*.csv"), ("テキストファイル", "*.txt"), ("すべてのファイル", "*.*")],
            title="CSVファイルを開く"
        )
        if not filepath:
            return

        # 文字コードの自動判別と読み込み
        encodings_to_try = ['utf-8-sig', 'utf-8', 'cp932', 'shift_jis']
        content = None
        detected_encoding = None
        for enc in encodings_to_try:
            try:
                with open(filepath, 'r', encoding=enc) as f:
                    content = f.read()
                detected_encoding = enc
                break
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        if content is None:
            messagebox.showerror("読み込みエラー", "対応する文字コードでファイルを開けませんでした。")
            return

        try:
            # CSVの形式（区切り文字など）を自動判別
            sniffer = csv.Sniffer()
            sample = "\n".join(line for line in content.splitlines()[:20] if line)
            if not sample: # ファイルが空か、空行のみの場合
                self._setup_treeview([[""]], False)
                return

            dialect = sniffer.sniff(sample)
            has_header = sniffer.has_header(sample)

            # 判別した形式でCSVをパース
            reader = csv.reader(io.StringIO(content), dialect)
            data = list(reader)

            # テーブルにデータを反映
            self._setup_treeview(data, has_header)

            # UIのフォーマット設定を更新
            self.encoding_var.set(detected_encoding)
            
            reverse_delimiter_map = {v: k for k, v in self.delimiter_map.items()}
            self.delimiter_var.set(reverse_delimiter_map.get(dialect.delimiter, 'カンマ (,)'))

            reverse_quoting_map = {v: k for k, v in self.quoting_map.items() if v != csv.QUOTE_NONNUMERIC}
            self.quoting_var.set(reverse_quoting_map.get(dialect.quoting, '必要時のみ'))

        except csv.Error as e:
            messagebox.showerror("CSV解析エラー", f"CSVファイルの形式を解析できませんでした。\n{e}")
        except Exception as e:
            messagebox.showerror("エラー", f"ファイルの読み込み中にエラーが発生しました:\n{e}")

    def get_csv_data(self):
        delimiter = self.delimiter_map[self.delimiter_var.get()]
        quoting_rule = self.quoting_map[self.quoting_var.get()]

        output = io.StringIO()
        writer = csv.writer(output, delimiter=delimiter, quoting=quoting_rule)

        all_items = self.tree.get_children()
        if not all_items:
            return ""

        if self.header_var.get():
            # ヘッダー行は最初のアイテム
            header_item_id = all_items[0]
            header_values = self.tree.item(header_item_id, 'values')
            writer.writerow(header_values)
            # データ行は2番目以降
            data_items = all_items[1:]
        else:
            # ヘッダーなし。すべてデータ行
            data_items = all_items

        # データ行の書き込み
        for item_id in data_items:
            values = self.tree.item(item_id, 'values')
            writer.writerow(values)

        return output.getvalue()

    def save_csv(self):
        csv_data = self.get_csv_data()
        encoding = self.encoding_var.get()
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSVファイル", "*.csv"), ("すべてのファイル", "*.*")],
            title="CSVファイルを保存"
        )
        if not filepath: return

        try:
            with open(filepath, 'w', newline='', encoding=encoding) as f:
                f.write(csv_data)
            messagebox.showinfo("成功", f"CSVファイルを保存しました:\n{filepath}")
        except Exception as e:
            messagebox.showerror("エラー", f"ファイルの保存に失敗しました:\n{e}")

    def copy_to_clipboard(self):
        csv_data = self.get_csv_data()
        self.clipboard_clear()
        self.clipboard_append(csv_data)
        messagebox.showinfo("成功", "クリップボードにコピーしました。")

    def show_quoting_help(self):
        """囲み文字ルールに関するヘルプを表示する"""
        help_text = """「囲み文字ルール」について

CSVを生成する際に、各セル（フィールド）をどのように囲み文字（通常はダブルクォーテーション "）で囲むかを指定するルールです。

---

■ 必要時のみ (QUOTE_MINIMAL)
最も一般的な設定です。データが壊れるのを防ぐために、最低限の場合にのみセルを囲みます。

  囲まれる条件:
    1. セル内に区切り文字（例: ,）が含まれる場合。
       (例: 東京, 日本 → "東京, 日本")
    2. セル内に囲み文字（"）自体が含まれる場合。
       (例: 彼は"OK"と言った → "彼は""OK""と言った")
    3. セル内に改行が含まれる場合。

  利点: ファイルサイズが不必要に大きくならず、データの安全性を保てます。

---

■ すべて囲む (QUOTE_ALL)
すべてのセルを、数値や文字列に関わらず囲み文字で囲みます。

  例: リンゴ → "リンゴ",  123 → "123"

  利点: どのセルが文字列かなどを厳密に定義したい場合に役立ちます。

---

■ 数値以外 (QUOTE_NONNUMERIC)
数値データは囲まず、文字列データのみを囲みます。

  例: リンゴ → "リンゴ",  123 → 123

  利点: データを受け取る側が、数値と文字列を明確に区別する必要がある場合に便利です。"""
        messagebox.showinfo("ヘルプ: 囲み文字ルール", help_text)

    def show_about(self):
        """このアプリケーションについての情報を表示する"""
        messagebox.showinfo(
            "CSV生成エディタについて",
            "CSV生成エディタ (ローカル版)\n\nバージョン: 1.5 (パフォーマンス改善版)\n作成者: Gemini Code Assist"
        )

if __name__ == "__main__":
    app = CsvEditor()
    app.mainloop()