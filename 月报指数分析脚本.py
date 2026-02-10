"""
月报-用于计算指数的YTD收益率、最大回撤率、波动率、夏普比率和卡玛比率

"""

# 载入包
import pandas as pd
import numpy as np
import os
import glob
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

class IndexAnalyzer:
    def __init__(self, start_date='2025-01-01', end_date='2025-12-31', q3_start='2025-10-09', q3_end='2025-12-31',risk_free_rate=0.0125):
        """
        初始化分析器，使得参数可以在函数间传递
        Args:
            start_date (str): YTD分析的开始日期，格式：'YYYY-MM-DD'
            end_date (str): YTD分析的结束日期，格式：'YYYY-MM-DD'
            q3_start (str): Q3分析的开始日期，格式：'YYYY-MM-DD'
            q3_end (str): Q3分析的结束日期，格式：'YYYY-MM-DD'
        """
        self.risk_free_rate = risk_free_rate 
        self.start_date = start_date
        self.end_date = end_date
        self.q3_start = q3_start
        self.q3_end = q3_end
        self.results = []

    def calculate_ytd_return(self, df):
        """计算YTD收益率"""
        if len(df) < 2:
            return np.nan
        
        start_value = df.iloc[0]['Index']
        end_value = df.iloc[-1]['Index']
        ytd_return = (end_value - start_value) / start_value
        return ytd_return
    
    def calculate_quarterly_return(self, df):
        """计算本季度收益率"""
        
        q3_data = df[(df['Date'] >= self.q3_start) & (df['Date'] <= self.q3_end)] # 过滤季度数据
        
        if len(q3_data) < 2:
            return np.nan
        
        start_value = q3_data.iloc[0]['Index']
        end_value = q3_data.iloc[-1]['Index']
        quarterly_return = (end_value - start_value) / start_value
        return quarterly_return
    
    def calculate_max_drawdown(self, df):
        """计算最大回撤率"""
        if len(df) < 2:
            return np.nan
        
        prices = df['Index'].values
        cumulative_max = np.maximum.accumulate(prices) # 求累计最大值
        drawdowns = (prices - cumulative_max) / cumulative_max 
        max_drawdown = np.min(drawdowns)
        return abs(max_drawdown)
    
    def calculate_quarterly_max_drawdown(self, df):
        """计算本季度最大回撤率"""
        
        q3_data = df[(df['Date'] >= self.q3_start) & (df['Date'] <= self.q3_end)] # 过滤季度数据
        
        if len(q3_data) < 2:
            return np.nan
        
        prices = q3_data['Index'].values
        cumulative_max = np.maximum.accumulate(prices)
        drawdowns = (prices - cumulative_max) / cumulative_max
        max_drawdown = np.min(drawdowns)
        return abs(max_drawdown)
    
    def calculate_volatility(self, df):
        """计算年化波动率"""

        if len(df) < 2:
            return np.nan
        
        # 计算日收益率
        df_copy = df.copy()
        df_copy['Daily_Return'] = df_copy['Index'].pct_change()
        daily_returns = df_copy['Daily_Return'].dropna()
        
        if len(daily_returns) == 0:
            return np.nan
        
        # 年化波动率（假设250个交易日）
        volatility = daily_returns.std() * np.sqrt(250)
        return volatility
    
    def calculate_quarterly_volatility(self, df):
        """计算本季度年化波动率"""
        
        q3_data = df[(df['Date'] >= self.q3_start) & (df['Date'] <= self.q3_end)] # 过滤季度数据
        
        if len(q3_data) < 2:
            return np.nan
        
        # 计算日收益率
        q3_copy = q3_data.copy()
        q3_copy['Daily_Return'] = q3_copy['Index'].pct_change()
        daily_returns = q3_copy['Daily_Return'].dropna()
        
        if len(daily_returns) == 0:
            return np.nan
        
        # 年化波动率（假设250个交易日）
        volatility = daily_returns.std() * np.sqrt(250)
        return volatility
    
    def calculate_sharpe_ratio(self, df):
        """计算夏普比率"""
        if len(df) < 2:
            return np.nan
        
        # 计算年化收益率（基于YTD收益率）
        ytd_return = self.calculate_ytd_return(df)
        # 将YTD收益率转换为年化收益率（假设从1月1日到8月31日，约243天）
        days_in_period = (df.iloc[-1]['Date'] - df.iloc[0]['Date']).days
        annualized_return = ytd_return * (365 / days_in_period)
        
        # 计算波动率
        volatility = self.calculate_volatility(df)
        
        if volatility == 0 or np.isnan(volatility):
            return np.nan
        
        # 夏普比率
        sharpe_ratio = (annualized_return - self.risk_free_rate) / volatility
        return sharpe_ratio
    
    def calculate_quarterly_sharpe_ratio(self, df):
        """计算本季度夏普比率"""
        
        q3_data = df[(df['Date'] >= self.q3_start) & (df['Date'] <= self.q3_end)] # 过滤季度数据
        
        if len(q3_data) < 2:
            return np.nan
        
        # 计算季度收益率并年化
        quarterly_return = self.calculate_quarterly_return(df)
        # 将季度收益率转换为年化收益率（假设从7月1日到8月31日，约62天）
        days_in_period = (q3_data.iloc[-1]['Date'] - q3_data.iloc[0]['Date']).days
        annualized_return = quarterly_return * (365 / days_in_period)
        
        # 计算季度波动率
        volatility = self.calculate_quarterly_volatility(df)
        
        if volatility == 0 or np.isnan(volatility):
            return np.nan
        
        # 夏普比率
        sharpe_ratio = (annualized_return - self.risk_free_rate) / volatility
        return sharpe_ratio
    
    def calculate_calmar_ratio(self, df):
        """计算卡玛比率"""
        if len(df) < 2:
            return np.nan
        
        # 计算年化收益率（基于YTD收益率）
        ytd_return = self.calculate_ytd_return(df)
        days_in_period = (df.iloc[-1]['Date'] - df.iloc[0]['Date']).days
        annualized_return = ytd_return * (365 / days_in_period)
        
        # 计算最大回撤
        max_drawdown = self.calculate_max_drawdown(df)
        
        if max_drawdown == 0 or np.isnan(max_drawdown):
            return np.nan
        
        # 卡玛比率
        calmar_ratio = annualized_return / max_drawdown
        return calmar_ratio
    
    def calculate_quarterly_calmar_ratio(self, df):
        """计算本季度卡玛比率"""
        # 过滤季度数据
        q3_data = df[(df['Date'] >= self.q3_start) & (df['Date'] <= self.q3_end)]
        
        if len(q3_data) < 2:
            return np.nan
        
        # 计算季度收益率并年化
        quarterly_return = self.calculate_quarterly_return(df)
        days_in_period = (q3_data.iloc[-1]['Date'] - q3_data.iloc[0]['Date']).days
        annualized_return = quarterly_return * (365 / days_in_period)
        
        # 计算季度最大回撤
        max_drawdown = self.calculate_quarterly_max_drawdown(df)
        
        if max_drawdown == 0 or np.isnan(max_drawdown):
            return np.nan
        
        # 卡玛比率
        calmar_ratio = annualized_return / max_drawdown
        return calmar_ratio
    
    def analyze_single_index(self, df):
        """分析单个指数文件"""
        
        # 计算YTD指标
        ytd_return = self.calculate_ytd_return(df)
        max_drawdown = self.calculate_max_drawdown(df)
        volatility = self.calculate_volatility(df)
        sharpe_ratio = self.calculate_sharpe_ratio(df)
        calmar_ratio = self.calculate_calmar_ratio(df)
        
        # 计算季度指标
        quarterly_return = self.calculate_quarterly_return(df)
        quarterly_max_drawdown = self.calculate_quarterly_max_drawdown(df)
        quarterly_volatility = self.calculate_quarterly_volatility(df)
        quarterly_sharpe_ratio = self.calculate_quarterly_sharpe_ratio(df)
        quarterly_calmar_ratio = self.calculate_quarterly_calmar_ratio(df)
        
        result = {
            'YTD收益率': ytd_return,
            'YTD最大回撤率': max_drawdown,
            'YTD年化波动率': volatility,
            'YTD夏普比率': sharpe_ratio,
            'YTD卡玛比率': calmar_ratio,
            'Q3收益率': quarterly_return,
            'Q3最大回撤率': quarterly_max_drawdown,
            'Q3年化波动率': quarterly_volatility,
            'Q3夏普比率': quarterly_sharpe_ratio,
            'Q3卡玛比率': quarterly_calmar_ratio,
            '数据起始日期': df.iloc[0]['Date'].strftime('%Y-%m-%d'),
            '数据结束日期': df.iloc[-1]['Date'].strftime('%Y-%m-%d'),
            '数据点数': len(df)
        }
        
        return result
    
def get_date_input(prompt, default_date):
        """获取用户输入的日期"""
        while True:
            user_input = input(f"{prompt} (默认: {default_date}): ").strip()
            if not user_input:
                return default_date
            
            try:
                # 验证日期格式
                datetime.strptime(user_input, '%Y-%m-%d')
                return user_input
            except ValueError:
                print("日期格式错误！请使用 YYYY-MM-DD 格式，例如：2025-01-01")
                continue
    

def main():
    """主函数"""
    print("=" * 60)
    print("           指数分析脚本")
    print("=" * 60)
    print("计算YTD和季度的收益率、最大回撤率、波动率、夏普比率和卡玛比率")
    print("=" * 60)
    
    # 获取用户自定义的时间范围
    print("\n请设置分析时间范围：")
    start_date = get_date_input("YTD分析开始日期", '2025-01-01')
    end_date = get_date_input("YTD分析结束日期", '2025-09-30')
    q3_start = get_date_input("季度分析开始日期", '2025-07-01')
    q3_end = get_date_input("季度分析结束日期", '2025-09-30')
    
    print(f"\n设置完成：")
    print(f"YTD分析期间: {start_date} 至 {end_date}")
    print(f"季度分析期间: {q3_start} 至 {q3_end}")

    analyzer = IndexAnalyzer(start_date, end_date, q3_start, q3_end)
    GA_df = pd.read_excel(r'GA净值和权益基准.xlsx', sheet_name='GA')
    results_GA = analyzer.analyze_single_index(GA_df)
    # print("GA:")
    # print(results_GA)
    # print("\n")
    Base_df = pd.read_excel(r'GA净值和权益基准.xlsx', sheet_name='权益基准')
    results_Base = analyzer.analyze_single_index(Base_df)
    # print("权益基准:")
    # print(results_Base)

    df = pd.DataFrame({
    '指标': list(results_GA.keys()),
    'GA': list(results_GA.values()),
    '权益基准': list(results_Base.values())
    })

    print("\n对比分析结果:")
    print(df.to_string(index=False))
    df.to_excel("指数分析汇总表.xlsx", index=False)

   
if __name__ == "__main__":
    target_dir = r'T:\月报模板'
    os.chdir(target_dir)
    print(f"工作目录: {os.getcwd()}")
    main()
    

