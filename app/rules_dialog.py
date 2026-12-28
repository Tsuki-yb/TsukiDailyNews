import json
from PySide6.QtWidgets import (QDialog,QFormLayout,QComboBox,QCheckBox,QSpinBox,QDialogButtonBox,QPlainTextEdit,QLabel,QMessageBox)
import portable_runtime as rt

def edit(parent):
    c=rt.config();d=QDialog(parent);d.setWindowTitle('素材规则与个人术语');d.resize(620,490)
    import taste_ui as paper
    form=QFormLayout(d);form.setContentsMargins(22,18,22,18);form.setSpacing(12)
    form.addRow(paper.heading('素材规则与个人术语','mast'))
    modes=QComboBox()
    for k,v in [('balanced','综合新闻'),('depth','深度报道'),('compare','多媒体对照'),('listening','听力训练'),('academic','学术英语'),('custom','自定义')]:
        modes.addItem(v,k)
    modes.setCurrentIndex(max(0,modes.findData(c.get('topic_mode','balanced'))))
    form.addRow('选题模式',modes)
    dedup=QCheckBox('合并相似事件（深度、对照模式除外）');dedup.setChecked(c.get('deduplicate_events',True));form.addRow('',dedup)
    limit=QSpinBox();limit.setRange(1,3000);limit.setValue(c.get('max_api_calls',240));form.addRow('每日 API 请求上限',limit)
    glossary=QPlainTextEdit();glossary.setPlaceholderText('Federal Reserve = 美联储\nbasis point = 基点')
    glossary.setPlainText('\n'.join(k+' = '+v for k,v in c.get('glossary',{}).items()))
    form.addRow('个人术语',glossary)
    form.addRow(QLabel('每行填写一组英文和译名，用等号分隔。变更适用于后续采集。'))
    buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Save).setObjectName('primary');buttons.button(QDialogButtonBox.Save).setText('保存');buttons.button(QDialogButtonBox.Cancel).setText('取消')
    def save():
        terms={}
        for n,line in enumerate(glossary.toPlainText().splitlines(),1):
            if not line.strip():continue
            k,sep,v=line.partition('=');k=k.strip();v=v.strip()
            if not sep or not k or not v or len(k)>90 or len(v)>100 or k in terms:
                return QMessageBox.warning(d,'术语格式错误',f'请检查第 {n} 行，术语不得重复或为空。')
            terms[k]=v
        new=rt.config();new.update(topic_mode=modes.currentData(),deduplicate_events=dedup.isChecked(),max_api_calls=limit.value(),glossary=terms)
        rt.store.save(new)
        import desktop_v2
        desktop_v2.cfg.update(new)
        d.accept()
    buttons.accepted.connect(save);buttons.rejected.connect(d.reject);form.addRow(buttons)
    d.exec()
