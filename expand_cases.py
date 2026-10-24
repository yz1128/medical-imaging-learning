from pathlib import Path
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

ROOT=Path(__file__).resolve().parent
ASSETS=ROOT/'assets'; ASSETS.mkdir(exist_ok=True)
plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'figure.facecolor':'#101e31','axes.facecolor':'#101e31','text.color':'#ecf7f5','axes.labelcolor':'#acc4cc','xtick.color':'#acc4cc','ytick.color':'#acc4cc','axes.edgecolor':'#46647a','font.size':12,'savefig.facecolor':'#101e31'})
rng=np.random.default_rng(17)
def save(fig,name):
    fig.tight_layout(pad=1.6); fig.savefig(ASSETS/name,dpi=150,bbox_inches='tight');plt.close(fig)
def clean(ax,title): ax.set_title(title,pad=12);ax.axis('off')
y,x=np.mgrid[-1:1:180j,-1:1:180j];brain=(x*x/.68**2+y*y/.86**2)<1
base=np.where(brain,.43+.10*np.cos(25*x)*np.cos(22*y)+rng.normal(0,.025,x.shape),0)
vent=((x/.16)**2+(y/.27)**2)<1;base[vent]=.12
lesion=((x-.27)/.16)**2+((y+.05)/.21)**2<1
image=base.copy();image[lesion]=.88
angle=np.arctan2((y+.05)/.21,(x-.27)/.16)
reference=np.sqrt(((x-.27)/.16)**2+((y+.05)/.21)**2)<1+.05*np.sin(3*angle)+.03*np.cos(5*angle)

# Conceptual images deliberately use a synthetic phantom, never patient labels.
fig,axs=plt.subplots(1,4,figsize=(13,3.8))
for ax,title in zip(axs,['① 输入影像','② 参考掩膜（模拟）','③ 模型预测（模拟）','④ 叠加看边界']):clean(ax,title)
pred=((x-.31)/.18)**2+((y+.035)/.205)**2<1
pred &= ~((x>.315)&(x<.37)&(y<-.195)&(y>-.255))  # A visible missing notch near the top.
intersection=np.count_nonzero(reference & pred)
dice=2*intersection/(np.count_nonzero(reference)+np.count_nonzero(pred))
iou=intersection/np.count_nonzero(reference | pred)
axs[0].imshow(image,cmap='gray',vmin=0,vmax=1)
axs[1].imshow(reference,cmap='gray');axs[1].contour(reference,levels=[.5],colors=['#83e4c7'],linewidths=2)
axs[2].imshow(pred,cmap='gray');axs[2].contour(pred,levels=[.5],colors=['#ff9eaa'],linewidths=2)
axs[3].imshow(image,cmap='gray',vmin=0,vmax=1)
axs[3].contourf(reference ^ pred,levels=[.5,1.5],colors=['#ffd58d'],alpha=.85)
axs[3].contour(reference,levels=[.5],colors=['#83e4c7'],linewidths=2.8)
axs[3].contour(pred,levels=[.5],colors=['#ff9eaa'],linewidths=2.8)
axs[3].text(.5,-.08,f'Dice {dice:.2f}  ·  IoU {iou:.2f}',transform=axs[3].transAxes,ha='center',fontsize=11,color='#ffd58d')
fig.suptitle('分割任务：参考标注与模型预测 · 教学模拟',fontsize=16);save(fig,'segmentation.png')
if '--segmentation-only' in sys.argv:
    raise SystemExit(0)
fig,axs=plt.subplots(1,3,figsize=(11,3.7))
for ax,title,img in zip(axs,['对比 A：病灶与背景接近','对比 B：病灶更亮','对比 C：周围组织也变亮'],[base+lesion*.08,image,base+lesion*.35+(((x-.27)**2+(y+.05)**2)<.14)*.12]):
    clean(ax,title);ax.imshow(img,cmap='gray',vmin=0,vmax=1)
fig.suptitle('多序列的价值：同一空间，不同对比 · 教学模拟，非真实 MRI 序列',fontsize=15);save(fig,'contrasts.png')
fig,axs=plt.subplots(1,3,figsize=(11,3.5))
textures=[np.ones((50,50))*.5,np.tile(np.linspace(.15,.85,50),(50,1)),np.tile([.2,.8],(50,25))]
for ax,title,img in zip(axs,['A：均匀','B：平缓变化','C：频繁交替'],textures):clean(ax,title);ax.imshow(img,cmap='gray',vmin=0,vmax=1)
fig.suptitle('平均灰度相同 ≠ 纹理相同 · 原始数组均值均为 0.5',fontsize=16);save(fig,'radiomics.png')
fig,axs=plt.subplots(1,3,figsize=(11,3.8));arr=np.arange(1,26).reshape(5,5);kernel=np.array([[0,-1,0],[-1,4,-1],[0,-1,0]])
for ax,title in zip(axs,['输入：5 × 5','卷积核：3 × 3','局部计算 → 一个响应']):clean(ax,title)
for ax,data in zip(axs[:2],[arr,kernel]):
    ax.imshow(data,cmap='Blues');
    for (i,j),v in np.ndenumerate(data):ax.text(j,i,str(v),ha='center',va='center',color='#102438')
axs[0].add_patch(Rectangle((-.5,-.5),3,3,fill=False,ec='#ff9eaa',lw=3));axs[2].text(.5,.6,'逐位置相乘，再相加',ha='center',fontsize=16);axs[2].text(.5,.36,'窗口滑动 → 特征图',ha='center',color='#83e4c7',fontsize=16)
fig.suptitle('卷积：用同一组权重检查不同局部区域 · 示意',fontsize=16);save(fig,'convolution.png')
fig,axs=plt.subplots(1,2,figsize=(10,4))
for ax,title in zip(axs,['局部窗口：先关注附近','注意力：按内容建立位置联系']):
    clean(ax,title);ax.set_xlim(-.5,5.5);ax.set_ylim(-.5,5.5)
    for i in range(6):
        for j in range(6):ax.add_patch(Rectangle((i-.4,j-.4),.8,.8,fc='#1b3a51',ec='#42637b'))
    ax.add_patch(Rectangle((1.6,1.6),.8,.8,fc='#ffd58d'))
for i in range(1,4):
    for j in range(1,4):axs[0].plot([2,i],[2,j],color='#83e4c7',lw=1)
for i,j in [(0,5),(5,4),(4,0),(1,4),(5,1)]:axs[1].plot([2,i],[2,j],color='#83e4c7',lw=2)
fig.suptitle('局部与长距离信息 · 关系示意，不是模型真实注意力图',fontsize=16);save(fig,'attention.png')
fig,axs=plt.subplots(1,3,figsize=(11,3.8))
for ax,shift,title,score in zip(axs,[0,.22,.8],['完全重合','部分重合','完全分离'],['Dice = 1.00','Dice ≈ 0.46','Dice = 0.00']):
    clean(ax,title);ax.set_xlim(-1.1,2.3);ax.set_ylim(-1,1.2);ax.set_aspect('equal')
    ax.add_patch(Circle((0,0),.5,facecolor='#83e4c7',edgecolor='#83e4c7',lw=3,alpha=.6))
    ax.add_patch(Circle((shift*2,0),.5,facecolor='#ff9eaa',edgecolor='#ff9eaa',lw=3,alpha=.5))
    if shift == 0:
        ax.add_patch(Circle((0,0),.5,fill=False,edgecolor='#83e4c7',lw=3,linestyle=(0,(6,4))))
        ax.add_patch(Circle((0,0),.5,fill=False,edgecolor='#ff9eaa',lw=2,linestyle=(6,(6,4))))
    ax.text(.5,.04,score,transform=ax.transAxes,ha='center',fontsize=14,color='#ecf7f5')
fig.suptitle('Dice = 2 × 交集 /（参考区域大小 + 预测区域大小）',fontsize=15);save(fig,'dice.png')
fig,axs=plt.subplots(1,2,figsize=(11,4));t=np.arange(1,61)
validation_loss=.65*np.exp(-t/13)+.21+.0005*np.maximum(t-24,0)**2
best_epoch=int(t[np.argmin(validation_loss)])
axs[0].plot(t,.9*np.exp(-t/16)+.08,label='训练损失',color='#83e4c7');axs[0].plot(t,validation_loss,label='验证损失',color='#ff9eaa');axs[0].axvline(best_epoch,color='#ffd58d',ls='--',label='验证损失最低：早停候选');axs[0].set_title('训练更好，验证却变差：过拟合');axs[0].legend(fontsize=9);axs[0].set_xlabel('训练轮数')
axs[1].plot(t,.9*np.exp(-t/16)+.08,label='训练损失',color='#83e4c7');axs[1].plot(t,.72*np.exp(-t/16)+.2,label='验证损失',color='#7bc8f7');axs[1].set_title('两条曲线逐步稳定：候选正常现象');axs[1].legend();axs[1].set_xlabel('训练轮数')
fig.suptitle('训练日志怎样读 · 人工构造曲线，不是实验结果',fontsize=15);save(fig,'learning-curves.png')
fig,ax=plt.subplots(figsize=(11,3.6));clean(ax,'同样 10,000 张切片，不等于 10,000 位独立患者');ax.set_xlim(0,11);ax.set_ylim(0,4)
for n,(label,color) in enumerate([('患者 A','#83e4c7'),('患者 B','#7bc8f7'),('患者 C','#ffd58d')]):
    ax.text(.1,3-n,label,va='center')
    for i in range(8):ax.add_patch(Rectangle((1.5+i*.38,2.65-n),.3,.65,fc=color,alpha=.8))
ax.text(1.5,.2,'每格仅示意，非固定数量切片',color='#ffd58d',fontsize=11)
ax.text(5.2,2.9,'错误：把各人的切片随机打散',color='#ff9eaa',fontsize=14);ax.text(5.2,1.8,'示意：A / B 开发，C 测试',color='#83e4c7',fontsize=14);ax.text(5.2,.7,'真实测试须纳入足够多独立患者',fontsize=12);save(fig,'patient-split.png')

def fig(file,alt,caption):
    return f'<figure class="lesson-figure"><a href="assets/{file}" target="_blank" rel="noopener"><img src="assets/{file}" alt="{alt}" loading="lazy"></a><figcaption>{caption} <span>点击图片可看大图。</span></figcaption></figure>'
def section(id,title,lead,body):return f'<section id="{id}" class="deep-lesson"><div class="section-head"><span class="kicker">ILLUSTRATED LESSON</span><h2>{title}</h2><p>{lead}</p></div>{body}</section>'
def cards(items):return '<div class="grid two">'+''.join(f'<article class="card"><h3>{t}</h3><p>{p}</p></article>' for t,p in items)+'</div>'

photo=''
if (ASSETS/'ct-brain.png').exists() and (ASSETS/'mri-brain.jpg').exists():
    photo=section('real-images','先看真实图像：CT 和 MRI 分别长什么样？','这两张图来自不同资料、不同个体和切面，只用于认识影像外观，不能据此直接比较诊断性能。', '<div class="grid two">'+fig('ct-brain.png','正常脑部轴位CT公开示例','真实 CT，轴位。Mikael Häggström，CC0；<a href="https://commons.wikimedia.org/wiki/File:CT_of_a_normal_brain,_axial_33.png">原图与许可</a>。未修改。')+fig('mri-brain.jpg','脑部MRI公开示例','真实脑部 MRI，矢状位。Wikimedia Commons 公有领域资料；<a href="https://commons.wikimedia.org/wiki/File:MRI_brain.jpg">原图与来源</a>。未修改。')+'</div>'+cards([('先找切面，再认结构','左图像从脚端向头端观察的横断面；右图从侧面呈现脑部结构。轴位、冠状位、矢状位是观察方向，CT、MRI 是成像方式，两组概念需要分开理解。'),('看灰度，也要问采集条件','CT 图像外周可看到较亮的骨性结构；MRI 的软组织对比受序列影响。同一种病灶在不同序列的明暗可能变化，因此不能简单把“更亮”当成“更严重”。')]))

pan=photo+section('case-segmentation','案例一：把“有肿瘤”变成“肿瘤在哪里”','教学情景：希望自动得到病灶轮廓，用于体积测量。下图完全由程序构造，用来解释标签和模型输出。',fig('segmentation.png','输入、参考掩膜、预测掩膜、轮廓叠加四图','青色为参考轮廓、粉色为预测轮廓，黄色标出两者不一致区域。图像和掩膜均为教学模拟；同一合成目标也用于多对比案例。图中 Dice 与 IoU 由模拟掩膜计算，边界差异可能影响体积测量。')+cards([('从输入走到输出','输入是灰度矩阵；标注者为每个位置定义背景或病灶；模型学习后输出每个位置的类别概率；通过固定规则转成掩膜。分类只需给一个类别，分割需要给出整幅空间答案。'),('体积怎样算？','假设掩膜包含 1,000 个病灶体素，体素间距为 1×1×2 mm，那么体积是 2,000 mm³，也就是 2 mL。这是算术示例；如果忽略间距只数格子，不同扫描就不可比较。'),('这个方向的标签成本','患者级“有/无肿瘤”标签较简单，但逐层轮廓需要时间，弱边界区域还可能存在标注者差异。研究中应核对标注规范、复核流程和一致性。'),('可以问什么研究问题？','例如：小病灶漏检是否更明显？换医院后 Dice 下降多少？模型给出的不确定区域能否提示人工复核？先确定问题，再考虑换网络。')]))+section('case-radiomics','案例二：影像组学究竟在提取什么？','把 ROI 转为一组数字后，再建立预测模型。下面三块纹理的平均强度相同，但排列方式不同。',fig('radiomics.png','均匀、渐变和交替三种平均值相同的纹理','教学合成纹理：原始数组均值为 0.5；渲染后的显示灰度约为 0.50/0.53/0.51。纹理特征可描述灰度变化与空间关系；某个特征值不自动等于某种病理。')+cards([('三类常见信息','形状特征描述体积、表面积和紧致程度；一阶特征描述强度分布；纹理特征描述相邻位置的灰度关系。输入 ROI、体素间距和灰度离散化规则会影响结果。'),('一个完整流程','先划分患者 → 在训练数据内拟合预处理和特征筛选 → 建模 → 固定模型后测试。若先用所有患者筛出与结局最相关的特征，再交叉验证，就已泄漏测试信息。'),('假想项目：病灶分型','可以把 MRI ROI 的特征与年龄等临床变量结合，研究两类病灶的区分。应比较“仅临床”“仅影像”“联合”三个模型，检验影像是否带来增量价值。'),('结果怎样解释？','模型相关性不等于生物学因果；高 AUC 不保证概率可信。还要考察校准、外部验证、标注扰动与扫描差异，才能知道关联是否稳定。')]))

evo=section('case-contrast','从多序列理解“特征学习”','同一目标在不同成像条件下可能呈现不同对比。模型要学会利用互补信息，同时避免只记住设备风格。',fig('contrasts.png','同一合成目标在三种强度对比下的表现','教学模拟：三幅图不是 T1/T2/FLAIR 的真实物理仿真，只展示“同一结构可以有不同对比”。')+cards([('为什么单个阈值会失败？','第一幅中目标与背景差别小，阈值容易漏掉；第三幅周围区域也亮，阈值可能把它们一起圈进来。规则依赖强度分布，因此换扫描条件后需重新检查。'),('多通道输入怎样理解？','同一患者配准后的多个 MRI 序列可以像不同信息通道一起输入模型。空间位置应对应；缺失序列、错误配准和方向翻转都会破坏这种对应。')]))+section('case-convolution','CNN 的第一步：卷积核到底做了什么？','先理解一次局部计算，再理解多个通道、多层网络怎样组合特征。',fig('convolution.png','5乘5输入与3乘3卷积核的局部运算','示例展示局部窗口和共享权重。边缘型卷积核只是教学例子，真实 CNN 的权重由训练学习。')+cards([('一次计算','取输入的一小块，与卷积核逐位置相乘再求和，产生一个响应值。窗口移动后形成一张特征图。响应大可表示该局部模式与卷积核较匹配。'),('网络为什么要多层？','前层可学习局部强度变化，后层组合更大范围的信息。但“每层一定对应某种医学结构”并无保证；需要用任务评价和可视化检查模型行为。'),('2D 与 3D 有什么区别？','2D 卷积处理平面邻域，计算相对轻；3D 卷积可利用层间信息，但更耗显存。厚层数据的层间分辨率较差，不能只因为维度更高就认定效果更好。'),('U-Net 为什么适合分割？','编码器把局部信息组合成语义；解码器恢复位置；跳跃连接提供较细的空间特征。训练中标签必须和输入经历对应的空间变换，否则模型会学到错误配对。')]))+section('case-attention','Transformer：远处的信息怎样帮助当前位置？','器官与病灶并非孤立像素。位置之间的关系有时能帮助判断目标属于什么结构。',fig('attention.png','局部窗口和内容驱动的长距离联系示意','黄色方格为当前关注位置。右图的连线是概念示意，不代表真实模型的注意力权重。')+cards([('局部信息与全局上下文','局部纹理像一块拼图，解剖位置和周围器官提供整幅图的约束。CNN 随层数增加也可扩大感受范围；Transformer 提供了另一种建模位置关系的方式。'),('为什么三维计算很贵？','若把体数据切成许多 token，全局自注意力需要比较大量位置对。窗口注意力、分层处理、裁剪与预训练是常见应对思路，具体成本取决于实现。'),('基础模型要验证什么？','先确认提示形式、支持维度、训练数据和输入预处理，再用自己的独立测试数据评价。模型能在公开例子上分割，不等于已覆盖目标人群和全部异常。'),('一个公平的比较例子','假设比较 U-Net 与 Transformer：保持患者划分、输入序列和评价规则一致，分别合理调参，再比较逐例表现、训练成本和外部测试。只展示最好的一张图不足以支持优劣结论。')]))

road=section('case-dice','动手算一次：Dice 高到底代表什么？','先把指标还原成集合运算，才能判断它有没有回答你的研究问题。',fig('dice.png','完全重合、部分重合、完全分离的区域对照','青色代表参考区域，粉色代表预测区域；完全重合时用两色虚线共同描边。三格 Dice 为 1.00、约 0.46、0.00；下文 0.80 是独立算例。图为教学模拟，没有对应真实患者。')+cards([('具体数字：Dice = 0.80','真实区域有 100 个体素，预测也有 100 个，交集为 80。Dice=2×80/(100+100)=0.80；IoU=80/(100+100−80)≈0.67。两者衡量相关，但数值尺度不同。'),('为什么还要看漏检？','较大病灶占据多数体素，整体重叠分数可能掩盖小病灶完全漏检。应按病例、病灶大小或任务目标分组，并检查漏检与边界误差。'),('空掩膜怎样处理？','若参考与预测都为空，公式分母为零。不同代码可能采用不同约定；先说明协议，不能在实验后挑一个有利的处理方式。'),('均值也会误导','两个模型平均 Dice 都为 0.80，失败病例可能完全不同。保留逐患者结果、分布图和最差案例，比只写一个均值更能定位问题。')]))+section('case-leakage','案例：为什么 10,000 张切片不等于 10,000 个样本？','同一患者相邻切片很相似，随机拆散后，模型可能在测试集中见到几乎重复的信息。',fig('patient-split.png','患者级分组与切片随机分组的区别','分组示意。A、B、C 是虚构患者编号，每格只代表一组切片，不对应固定数量。真实测试集须纳入足够多独立患者，并考虑中心、时间点和重复扫描等相关结构。')+cards([('错误流程会发生什么？','先把所有切片混合，再随机分训练测试；同一位患者的外观、设备特征甚至相邻病灶切面出现在两边，模型可借这些相关性获得虚高结果。'),('正确做法如何落地？','先建立患者清单，再按患者 ID 生成训练、验证和测试列表，最后从各列表展开成切片或 patch。所有序列与时间点通常跟随患者分组。'),('预处理也会泄漏','全数据拟合标准化参数、用测试结果反复挑阈值、用全体标签选特征都会泄漏。模型选择与阈值选择应在开发数据内完成。'),('最小检查表','检查患者 ID 集合无交集；检查重复文件和重复检查；保存划分文件；记录用于选模型的数据。若能获得独立医院数据，再设计外部验证。')]))+section('case-training','训练曲线怎么读？从图形定位问题','曲线是排查线索，不能独自证明模型泛化。结合数据检查与逐例结果来判断。',fig('learning-curves.png','过拟合与相对稳定训练的两组人工曲线','人工构造的教学曲线，不是当前项目的真实实验。虚线标出验证损失最低点，可作早停候选；最终测试另行保留。')+cards([('训练下降，验证上升','可能开始过拟合，也可能验证集分布不同或样本过少。先检查标签与划分，再考虑早停、正则化、合理增强或简化模型。不要用测试集来选训练轮次。'),('训练和验证都很差','可能学习率不合适、损失与标签类型不匹配、掩膜错位、类别映射错误，或模型没有看到有效目标。先做 1–2 例过拟合测试，检查训练管线能否学习。'),('曲线好看但图像很差','可能指标计算包含大量背景，或类别编码、空间还原出错。把输入、真值和预测并排画出来，按每个类别检查，而不是只看日志。'),('第一份实验报告怎么写？','记录固定划分、训练配置、验证最优轮次和推理方式；报告逐例指标，选典型成功与失败案例；列出与原论文的差异，再决定下一个单变量实验。')]))

for name,content in [('panorama.html',pan),('evolution.html',evo),('roadmap.html',road)]:
    p=ROOT/name;s=p.read_text(encoding='utf-8')
    if 'class="deep-lesson"' not in s:
        # Place illustrated lessons immediately after the hero for ready access.
        end=s.index('</section>')+len('</section>');s=s[:end]+content+s[end:]
    p.write_text(s,encoding='utf-8')
print('Illustrations and case lessons ready')

if (ASSETS/'medsam-demo.png').exists():
    p=ROOT/'panorama.html';s=p.read_text(encoding='utf-8')
    if 'id="real-ct"' not in s:
        content=section('real-ct','真实影像案例：先看一张腹部 CT','来自 MedSAM 官方代码库的演示图，展示真实影像外观。这里不对图片中的个体作诊断，也没有将教学掩膜套用在该图上。', '<div class="grid two">'+fig('medsam-demo.png','MedSAM 官方仓库的腹部 CT 演示图','原图未修改。来源：Ma 等，<a href="https://github.com/bowang-lab/MedSAM/blob/main/assets/img_demo.png">MedSAM 官方演示文件</a>；仓库 <a href="assets/MedSAM-LICENSE.txt">Apache-2.0 许可文本</a>。')+'<article class="card"><h3>按四个问题观察</h3><p>① 这是一张横断面切片，不是完整三维检查。<br>② 不同组织呈现不同灰度，骨性结构通常较亮。<br>③ 这是已导出的 PNG，不能直接把屏幕灰度当成原始 CT 值。<br>④ 只有图像，没有专家掩膜时，不能凭空计算分割 Dice。</p><h3 style="margin-top:20px">和科研任务怎样连接？</h3><p>分类需要明确诊断或分型标签；分割需要空间轮廓；预后研究还需要随访。图像本身不会自动携带所有研究答案。</p></article></div>')
        end=s.index('</section>')+len('</section>');s=s[:end]+content+s[end:];p.write_text(s,encoding='utf-8')

p=ROOT/'index.html';s=p.read_text(encoding='utf-8')
if 'id="picture-guide"' not in s:
    content=section('picture-guide','从图与案例进入学习','每张图都有对应解释和案例。点击下面的入口，直接进入详细讲解。','<div class="grid three">'+''.join(f'<a class="card card-link" href="{page}#{anchor}"><img class="preview-image" src="assets/{asset}" alt="{title}"><h3>{title}</h3><p>{desc}</p></a>' for page,anchor,asset,title,desc in [('panorama.html','case-segmentation','segmentation.png','分割前后对照','从灰度影像到掩膜，再到病灶体积。'),('evolution.html','case-convolution','convolution.png','卷积怎样工作','用局部运算解释 CNN 为何能学习特征。'),('roadmap.html','case-training','learning-curves.png','看懂训练曲线','结合曲线与案例定位过拟合和数据问题。')])+'</div>')
    end=s.index('</section>')+len('</section>');s=s[:end]+content+s[end:];p.write_text(s,encoding='utf-8')

p=ROOT/'glossary.html';s=p.read_text(encoding='utf-8')
if 'id="case-terms"' not in s:
    entries=[('svm','SVM','支持向量机，一类传统机器学习方法。可接收人为提取的特征，学习区分类别的边界；特征处理与参数选择仍需限制在训练数据内。'),('feature-map','特征图','卷积等运算产生的空间响应矩阵。不同通道可响应不同模式，它通常不是一张可直接当成诊断结论的影像。'),('token','Token','模型处理的序列单元。视觉 Transformer 常把图像块编码成 token；切块大小与数量影响空间细节和计算量。'),('early-stop','早停','根据开发集的验证表现，在训练继续却不再改善时停止，并保留合适检查点。不能用最终测试集反复决定停止时机。'),('regularization','正则化','限制模型过度适应训练样本的一组办法，例如权重衰减。它可能改善泛化，但不能修复数据泄漏或错误标签。'),('learning-rate','学习率','优化器更新参数时控制步长的量。过大可能不稳定，过小可能学习缓慢；应结合训练曲线选择。'),('epoch','训练轮数','完整遍历一遍训练数据通常称一个 epoch。一次参数更新叫一个训练步；patch 采样任务的实际定义要看代码。'),('reconstruction-kernel','重建核','CT 重建中的滤波设置，影响锐度与噪声等图像外观。不同设置会影响纹理特征和模型表现，应记录在数据说明中。')]
    block='<section id="case-terms"><div class="section-head"><h2>案例中的补充术语</h2></div><div class="glossary-grid">'+''.join(f'<article class="term-card" id="{id}"><h3>{name}</h3><p>{definition}</p></article>' for id,name,definition in entries)+'</div></section>'
    s=s.replace('</main>',block+'</main>');p.write_text(s,encoding='utf-8')
