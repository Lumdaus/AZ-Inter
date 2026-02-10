import pandas as pd
import azpy
import numpy as np
from datetime import datetime,timedelta
import xlwings as xw
import warnings
import os
from pins import board_rsconnect

def get_board():
    API_KEY = "WYANETWAAAfsqjXs4TTZPDLV44ZERRLa"
    SERVER = "http://10.8.11.57"
    board = board_rsconnect(server_url=SERVER, api_key=API_KEY,cache=None)
    return board
board=get_board()

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
warnings.filterwarnings("ignore")

bankname=board.pin_read("guanglin.huang/BankCorrect")
bankname=bankname.rename(columns={"issuer":"发行人"})

entity=board.pin_read("guanglin.huang/SecurityEntity")
entity=entity[['证券名称','发行人','担保人','注册省','注册市']]
entity=entity.rename(columns={"注册省":"非标省","注册市":"非标市"})
entity=entity.drop_duplicates()

r1=board.pin_read("guanglin.huang/RatingsandSWSector")
r=r1.rename(columns={"主体":"最终偿债人"})
rgroup=r1.rename(columns={"主体":"最终偿债人集团"})

ratings=r[['最终偿债人','内部评级','外部评级','适用评级']]
SWsector=r[['最终偿债人','申万行业']]

ratingsgroup=rgroup[['最终偿债人集团','内部评级','外部评级','适用评级']]
SWsectorgroup=rgroup[['最终偿债人集团','申万行业']]


stockpool=board.pin_read("guanglin.huang/StockPool")
stockpool=stockpool.rename(columns={"SEC_CODE2":"证券代码","SW行业":"股票申万行业","分类":"股票分类"})
stockpool = stockpool.drop_duplicates(subset="证券代码")

fundpool=board.pin_read("guanglin.huang/FundPool")
fundpool=fundpool[['SEC_CODE','分类']]
fundpool=fundpool.rename(columns={"SEC_CODE":"证券代码","分类":"基金分类"})
fundpool = fundpool.drop_duplicates(subset="证券代码")

uogroup=board.pin_read("guanglin.huang/UOGroup")

mandate = {'UVL_05': 'UVL', 'UVL_10': 'UVL', 'UVL_B5': 'UVL', 'UVL_C5': 'UVL', 'UVL_A10': 'UVL', 'UVL_B10': 'UVL','Par1':'Par','Par3':'Par','Par4':'Par','Par5':'Par','Par6':'Par','Par7':'Par'}

SAAac=board.pin_read("guanglin.huang/SAAac")
SAAac.drop(columns=['资产类别中文'], inplace=True)

def stock_merge(df_main, df_ref):
    # 生成映射字典（O(1)查询）
    class_map = df_ref.set_index("证券代码")["股票分类"].to_dict()
    industry_map = df_ref.set_index("证券代码")["股票申万行业"].to_dict()
    
    # 向量化操作（比apply快10倍）
    stock_mask = df_main["资产类别"] == "Stock"
    df_main.loc[stock_mask, "股票分类"] = (
        df_main.loc[stock_mask, "证券代码"]
        .map(class_map)
        .fillna(df_main.loc[stock_mask, "股票分类"])
    )
    
    # 动态列插入（保持原始结构）
    expiry_idx = df_main.columns.get_loc("到期日期")
    df_main.insert(expiry_idx + 1, "股票申万行业", df_main["证券代码"].map(industry_map))
    
    return df_main

def fill_existing_fund_class(df_main, df_fund):
    # 步骤1：建立基金分类映射字典
    fund_map = df_fund.set_index("证券代码")["基金分类"].to_dict()
    
    # 步骤2：向量化填充（保留原非空值）
    mask = df_main["基金分类"].isna()
    df_main.loc[mask, "基金分类"] = df_main.loc[mask, "证券代码"].map(fund_map)
    
    return df_main


def conditional_replace(df_main, df_entity):
    # 步骤1：建立映射字典
    issuer_map = df_entity.set_index("证券名称")["发行人"].to_dict()
    guarantor_map = df_entity.set_index("证券名称")["担保人"].to_dict()
    province_map = df_entity.set_index("证券名称")["非标省"].to_dict()
    city_map = df_entity.set_index("证券名称")["非标市"].to_dict()
    
    # 步骤2：获取可以匹配的证券名称
    matched_names = set(df_main["证券名称"]).intersection(set(df_entity["证券名称"]))
    
    # 步骤3：仅替换能匹配的记录
    for name in matched_names:
        mask = df_main["证券名称"] == name
        df_main.loc[mask, "发行人"] = issuer_map[name]
        df_main.loc[mask, "担保人"] = guarantor_map[name]
        df_main.loc[mask, "非标省"] = province_map[name]
        df_main.loc[mask, "非标市"] = city_map[name]
    
    return df_main
def correct_issuer(df_main, df_bank):
    # 步骤1：建立发行人修正映射字典
    issuer_correction = df_bank.set_index("发行人")["修正issuer"].to_dict()
    
    # 步骤2：获取需要修正的发行人名单
    correctable_issuers = set(df_main["发行人"]).intersection(issuer_correction.keys())
    
    # 步骤3：执行条件替换
    for issuer in correctable_issuers:
        mask = df_main["发行人"] == issuer
        df_main.loc[mask, "发行人"] = issuer_correction[issuer]
    
    return df_main


def fill_special_issuer(df):
    # 条件1：发行人为空且证券名称为活期存款-人民币
    condition = df["发行人"].isna() & (df["证券名称"] == "活期存款-人民币")
    
    # 创建各个银行的掩码
    pufa_mask = df["账套"].str.contains("浦发", na=False)
    jianhang_mask = df["账套"].str.contains("建行", na=False)
    gonghang_mask = df["账套"].str.contains("工行", na=False)
    
    # 根据账套内容分别赋值
    df.loc[condition & pufa_mask, "发行人"] = "上海浦东发展银行股份有限公司"
    df.loc[condition & jianhang_mask, "发行人"] = "中国建设银行股份有限公司"
    df.loc[condition & gonghang_mask, "发行人"] = "中国工商银行股份有限公司"
    
    return df

def clear_regional_data(df):
    # 创建条件掩码
    condition = (df["非标省"].notna() | df["非标市"].notna()) & (df["是否非标"] == 0)
    df.loc[condition, ["非标省", "非标市"]] = None
    return df


def process(date,sheet='GA持仓'):
    sql=f'''
    select ref_date as 日期,hs_fund_name as 账套,REPLACE(ptf_code, ' I9', '') as 账户代码,
    null as 合并账户,ac as 资产类别,ac_cn as 资产类别中文,
    sec_name as 证券名称,sec_code as 证券代码,ias as 会计分类,qty as 数量,cost_lc as 成本,
    AMORTIZED_LC as 折溢价,IMPAIRED_LC as 减值准备,ugl_lc as 未实现损益,ACCRUED_LC as 应计利息,
    RECV_DVD_LC as 应收红利,TENOR as 剩余期限,av_mv_lc as 市值全价,av_bv_lc as 账面价值全价,
    av_mv_lc+RECV_DVD_LC as 市值全价含红利,av_bv_lc+RECV_DVD_LC as 账面全价含红利,
    CPN_RATE_ISSUE as 票面利率,ytm_ac_opt as 行权收益率,dur_mod_opt as 行权久期,market as 市场,
    issue_date as 发行日期,mty_date as 到期日期,null as 股票分类,null as 基金分类,is_liab as 是否负债,
    IS_EQ as 是否权益,is_cpn_ast as 是否生息资产,null as 是否信用资产,is_non_std_debt as 是否非标,issuer as 发行人,guarantor as 担保人,
    amp_mgr as 管理人,null as 非标省,null as 非标市,null as 最终偿债人
    from pq.idb_view_holding_i9 where ref_date=date'{date}' and is_azcl=1
    order by 账户代码,资产类别中文
    '''
    basicdata=azpy.db_read('pqread',sql).to_pandas()

    hk_mask = (basicdata["市场"].str.contains("港通")) & (basicdata["资产类别"] == "Stock")
    basicdata.loc[hk_mask, "证券代码"] = (
        basicdata.loc[hk_mask, "证券代码"]
        .str[0:5]  # 取第1-5位
        .str.cat([".HK"] * hk_mask.sum())  # 拼接.HK后缀
    )
    basicdata["合并账户"] = basicdata["账户代码"].apply(lambda x: mandate.get(x, x))

    

    basicdata = stock_merge(basicdata, stockpool)
    basicdata = fill_existing_fund_class(basicdata, fundpool)
    basicdata = conditional_replace(basicdata, entity)
    basicdata = correct_issuer(basicdata, bankname)
    basicdata = fill_special_issuer(basicdata)
    basicdata.loc[basicdata["担保人"] == "无", "担保人"] = None
    basicdata.loc[basicdata["担保人"] == "铁路建设基金", "担保人"] = None
    basicdata.loc[basicdata["管理人"] == "无", "管理人"] = None
    basicdata["最终偿债人"] = basicdata["担保人"].fillna(basicdata["发行人"])
    basicdata = clear_regional_data(basicdata)
    basicdata = basicdata.merge(ratings, on="最终偿债人", how="left")
    basicdata["申万行业"] = basicdata[basicdata["资产类别"]!="Stock"]["最终偿债人"].map(SWsector.set_index("最终偿债人")["申万行业"])
    basicdata.loc[basicdata['资产类别'] == 'Stock', '申万行业'] = basicdata['股票申万行业']
    

    finance_keywords = ["基金管理", "资产管理", "理财"]
    bank_keywords = ["银行"]
    finance_mask = basicdata["最终偿债人"].str.contains("|".join(finance_keywords), na=False)
    bank_mask = basicdata["最终偿债人"].str.contains("|".join(bank_keywords), na=False)
    basicdata.loc[finance_mask & basicdata["申万行业"].isna(), "申万行业"] = "非银金融"
    basicdata.loc[bank_mask & basicdata["申万行业"].isna(), "申万行业"] = "银行"
    basicdata=basicdata.rename(columns={"内部评级":"最终偿债人内部评级","外部评级":"最终偿债人外部评级","适用评级":"最终偿债人适用评级","申万行业":"最终偿债人申万行业"})

    basicdata = basicdata.merge(uogroup, on="最终偿债人", how="left")
    basicdata = basicdata.merge(ratingsgroup, on="最终偿债人集团", how="left")
    basicdata["申万行业"] = basicdata[basicdata["资产类别"]!="Stock"]["最终偿债人集团"].map(SWsectorgroup.set_index("最终偿债人集团")["申万行业"])
    basicdata.loc[basicdata['资产类别'] == 'Stock', '申万行业'] = basicdata['股票申万行业']
    basicdata.drop(columns=['股票申万行业'], inplace=True)

    finance_keywords = ["基金管理", "资产管理", "理财"]
    bank_keywords = ["银行"]
    finance_mask = basicdata["最终偿债人集团"].str.contains("|".join(finance_keywords), na=False)
    bank_mask = basicdata["最终偿债人集团"].str.contains("|".join(bank_keywords), na=False)
    basicdata.loc[finance_mask & basicdata["申万行业"].isna(), "申万行业"] = "非银金融"
    basicdata.loc[bank_mask & basicdata["申万行业"].isna(), "申万行业"] = "银行"
    basicdata=basicdata.rename(columns={"内部评级":"最终偿债人集团内部评级","外部评级":"最终偿债人集团外部评级","适用评级":"最终偿债人集团适用评级","申万行业":"最终偿债人集团申万行业"})
    

    

    # 是否优先级
    basicdata['是否优先级产品'] = (basicdata['证券名称'].str.contains('优先级', na=False) & 
                            basicdata['资产类别'].str.contains('IAMP', na=False)).astype(int)

    # 是否权益优先级
    basicdata['是否权益优先级产品'] = (basicdata['证券名称'].str.contains('优先级', na=False) & 
                                basicdata['资产类别'].str.contains('IAMP', na=False) & 
                                (basicdata.get('是否权益', 0) == 1)).astype(int)
    

    

    mask = (basicdata["资产类别"] == "Receivable") & (basicdata["证券名称"].str.contains("应收红利"))
    basicdata.loc[mask, ["市值全价含红利", "账面全价含红利"]] = 0
    basicdata = basicdata.merge(SAAac, on="资产类别", how="left")
    basicdata.loc[basicdata['SAA二级'] == '    国债及准政府债', '申万行业'] = '国债&准政府债'
    basicdata['是否信用资产'] = ((basicdata['是否生息资产'] == 1) & (basicdata['SAA二级'] != '    国债及准政府债')).astype(int)
    basicdata.drop(columns=['申万行业'], inplace=True)

    #maskST = basicdata['是否优先级产品'] == 1
    #basicdata.loc[maskST, 'SAA一级'] = '固定收益类'
    #basicdata.loc[maskST, 'SAA二级'] = '    信用品种'
    #basicdata.loc[maskST, 'SAA三级'] = '        优先级'

    wb=xw.Book.caller()
    sheet = wb.sheets[sheet]
    sheet.range('A1').value = [basicdata.columns.tolist()] + basicdata.values.tolist()
    wb.save()

def processiamp(date,sheet='IAMP持仓'):
    sql=f'''
    select ref_date as 日期,hs_fund_name_full as 账套,ptf_code as 账户代码,
    null as 合并账户,ac as 资产类别,ac_cn as 资产类别中文,
    sec_name as 证券名称,sec_code as 证券代码,ias as 会计分类,qty as 数量,cost_lc as 成本,
    AMORTIZED_LC as 折溢价,IMPAIRED_LC as 减值准备,ugl_lc as 未实现损益,ACCRUED_LC as 应计利息,
    RECV_DVD_LC as 应收红利,TENOR as 剩余期限,av_mv_lc as 市值全价,av_bv_lc as 账面价值全价,
    av_mv_lc+RECV_DVD_LC as 市值全价含红利,av_bv_lc+RECV_DVD_LC as 账面全价含红利,
    CPN_RATE_ISSUE as 票面利率,ytm_ac_opt as 行权收益率,dur_mod_opt as 行权久期,market as 市场,
    issue_date as 发行日期,mty_date as 到期日期,null as 股票分类,null as 基金分类,is_liab as 是否负债,
    IS_EQ as 是否权益,is_cpn_ast as 是否生息资产,null as 是否信用资产,is_non_std_debt as 是否非标,issuer as 发行人,guarantor as 担保人,
    amp_mgr as 管理人,null as 非标省,null as 非标市,null as 最终偿债人
    from pq.idb_view_holding where ref_date=date'{date}' and (IS_PTF_IAMP=1 or IS_PTF_SP=1)
    order by 账户代码,资产类别中文
    '''
    basicdata=azpy.db_read('pqread',sql).to_pandas()
    hk_mask = (basicdata["市场"].str.contains("港通")) & (basicdata["资产类别"] == "Stock")
    basicdata.loc[hk_mask, "证券代码"] = (
        basicdata.loc[hk_mask, "证券代码"]
        .str[0:5]  # 取第1-5位
        .str.cat([".HK"] * hk_mask.sum())  # 拼接.HK后缀
    )
    basicdata["合并账户"] = basicdata["账户代码"]
    
    basicdata = stock_merge(basicdata, stockpool)
    basicdata = fill_existing_fund_class(basicdata, fundpool)
    basicdata = conditional_replace(basicdata, entity)
    basicdata = correct_issuer(basicdata, bankname)
    basicdata = fill_special_issuer(basicdata)
    basicdata.loc[basicdata["担保人"] == "无", "担保人"] = None
    basicdata.loc[basicdata["担保人"] == "铁路建设基金", "担保人"] = None
    basicdata.loc[basicdata["管理人"] == "无", "管理人"] = None
    basicdata["最终偿债人"] = basicdata["担保人"].fillna(basicdata["发行人"])
    basicdata = clear_regional_data(basicdata)
    basicdata = basicdata.merge(ratings, on="最终偿债人", how="left")
    basicdata["申万行业"] = basicdata[basicdata["资产类别"]!="Stock"]["最终偿债人"].map(SWsector.set_index("最终偿债人")["申万行业"])
    basicdata.loc[basicdata['资产类别'] == 'Stock', '申万行业'] = basicdata['股票申万行业']
    

    finance_keywords = ["基金管理", "资产管理", "理财"]
    bank_keywords = ["银行"]
    finance_mask = basicdata["最终偿债人"].str.contains("|".join(finance_keywords), na=False)
    bank_mask = basicdata["最终偿债人"].str.contains("|".join(bank_keywords), na=False)
    basicdata.loc[finance_mask & basicdata["申万行业"].isna(), "申万行业"] = "非银金融"
    basicdata.loc[bank_mask & basicdata["申万行业"].isna(), "申万行业"] = "银行"
    basicdata=basicdata.rename(columns={"内部评级":"最终偿债人内部评级","外部评级":"最终偿债人外部评级","适用评级":"最终偿债人适用评级","申万行业":"最终偿债人申万行业"})

    basicdata = basicdata.merge(uogroup, on="最终偿债人", how="left")
    basicdata = basicdata.merge(ratingsgroup, on="最终偿债人集团", how="left")
    basicdata["申万行业"] = basicdata[basicdata["资产类别"]!="Stock"]["最终偿债人集团"].map(SWsectorgroup.set_index("最终偿债人集团")["申万行业"])
    basicdata.loc[basicdata['资产类别'] == 'Stock', '申万行业'] = basicdata['股票申万行业']
    basicdata.drop(columns=['股票申万行业'], inplace=True)

    finance_keywords = ["基金管理", "资产管理", "理财"]
    bank_keywords = ["银行"]
    finance_mask = basicdata["最终偿债人集团"].str.contains("|".join(finance_keywords), na=False)
    bank_mask = basicdata["最终偿债人集团"].str.contains("|".join(bank_keywords), na=False)
    basicdata.loc[finance_mask & basicdata["申万行业"].isna(), "申万行业"] = "非银金融"
    basicdata.loc[bank_mask & basicdata["申万行业"].isna(), "申万行业"] = "银行"
    basicdata=basicdata.rename(columns={"内部评级":"最终偿债人集团内部评级","外部评级":"最终偿债人集团外部评级","适用评级":"最终偿债人集团适用评级","申万行业":"最终偿债人集团申万行业"})

    # 是否优先级
    basicdata['是否优先级产品'] = (basicdata['证券名称'].str.contains('优先级', na=False) & 
                            basicdata['资产类别'].str.contains('IAMP', na=False)).astype(int)

    # 是否权益优先级
    basicdata['是否权益优先级产品'] = (basicdata['证券名称'].str.contains('优先级', na=False) & 
                                basicdata['资产类别'].str.contains('IAMP', na=False) & 
                                (basicdata.get('是否权益', 0) == 1)).astype(int)
    

    mask = (basicdata["资产类别"] == "Receivable") & (basicdata["证券名称"].str.contains("应收红利"))
    basicdata.loc[mask, ["市值全价含红利", "账面全价含红利"]] = 0
    basicdata = basicdata.merge(SAAac, on="资产类别", how="left")
    basicdata.loc[basicdata['SAA二级'] == '    国债及准政府债', '申万行业'] = '国债&准政府债'
    basicdata['是否信用资产'] = ((basicdata['是否生息资产'] == 1) & (basicdata['SAA二级'] != '    国债及准政府债')).astype(int)
    basicdata.drop(columns=['申万行业'], inplace=True)

    #maskST = basicdata['是否优先级产品'] == 1
    #basicdata.loc[maskST, 'SAA一级'] = '固定收益类'
    #basicdata.loc[maskST, 'SAA二级'] = '    信用品种'
    #basicdata.loc[maskST, 'SAA三级'] = '        优先级'

    maskLia = basicdata['是否负债'] == 1   #这一步是三方产品的特殊，需要把负债转为“负资产”
    basicdata.loc[maskLia, 'SAA一级'] = '固定收益类'
    basicdata.loc[maskLia, 'SAA二级'] = '    现金及流动性'
    basicdata.loc[maskLia, 'SAA三级'] = '    现金及流动性'
    
    basicdata['是否负债'] = 0  #也是强制修改

    wb=xw.Book.caller()
    sheet = wb.sheets[sheet]
    sheet.range('A1').value = [basicdata.columns.tolist()] + basicdata.values.tolist()
    wb.save()

def gaoniamp(date,sheet='产品客户'):
    sql1=f'''
    SELECT A.持仓账户, A.产品名称, C.账户代码, A.持有数量, C.总产品份额, CASE WHEN C.总产品份额 = 0 OR C.总产品份额 IS NULL THEN 0 ELSE A.持有数量 / C.总产品份额 END AS 占比
    FROM 
        (SELECT ptf_code AS 持仓账户, sec_name AS 产品名称, REPLACE(sec_code,'.OTC','') AS TA代码, QTY AS 持有数量
        FROM pq.idb_view_holding_i9
        WHERE ref_date = DATE'{date}' and is_azcl=1 and is_iamp=1 and issuer='安联保险资产管理有限公司') A
    INNER JOIN 
        (SELECT ta_prod_code as TA代码, ptf_code as 账户代码
        FROM pq.IDB_PARAM_TA_PROD) B
    ON A.TA代码 = B.TA代码
    INNER JOIN 
        (SELECT ptf_code as 账户代码, sum(total_share) AS 总产品份额
        FROM pq.idb_view_ta_nav
        WHERE ref_date=date'{date}' and share_type<>'Virtual-Total'
        GROUP BY ptf_code) C
    ON B.账户代码 = C.账户代码
    '''
    df1=azpy.db_read('pqread',sql1).to_pandas()
    wb=xw.Book.caller()
    sheet = wb.sheets[sheet]
    sheet.range('A1').value = [df1.columns.tolist()] + df1.values.tolist()
    wb.save()


def getgrgr(date,sheet='GRGR'):
    formatted_date = date.replace("-", "")
    folder_paths = [
    r"T:\RPA导出文件",
    r"T:\3_风险管理部\RPA导出文件"]

    # 选择第一个存在的路径
    selected_path = None
    for path in folder_paths:
        if os.path.exists(path):
            selected_path = path
            break
    if selected_path is None:
        raise FileNotFoundError("两个路径都未找到！")
    # 使用选中的路径
    folder_path = selected_path
    full_path = os.path.join(folder_path, formatted_date, f"O3.2证券池_{formatted_date}.xls")
    grgr_df = pd.read_excel(full_path, sheet_name='GRGR', usecols=['证券代码', '证券名称'],dtype={'证券代码': str, '证券名称': str})
    grgr_df['证券代码'] = grgr_df['证券代码'].apply(lambda x: "'" + str(x))
    
    wb=xw.Book.caller()
    sheet = wb.sheets[sheet]
    sheet.range('A1').value = [grgr_df.columns.tolist()] + grgr_df.values.tolist()
    wb.save()



