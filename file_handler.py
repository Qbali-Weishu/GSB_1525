import os
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path


class FileHandler:
    """文件处理类，支持Excel和CSV文件的读写"""

    SUPPORTED_FORMATS = ['.xlsx', '.xls', '.csv']

    @classmethod
    def is_supported_format(cls, file_path: str) -> bool:
        """检查文件格式是否支持"""
        ext = Path(file_path).suffix.lower()
        return ext in cls.SUPPORTED_FORMATS

    @classmethod
    def read_file(cls, file_path: str) -> Tuple[Dict[str, pd.DataFrame], List[str]]:
        """
        读取Excel或CSV文件
        
        Args:
            file_path: 文件路径
        
        Returns:
            Tuple[工作表数据字典, 工作表名称列表]
            - 对于Excel: key为工作表名，value为DataFrame
            - 对于CSV: key为'Sheet1'，value为DataFrame
        """
        file_path = Path(file_path)
        ext = file_path.suffix.lower()

        if ext == '.csv':
            df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
            return {'Sheet1': df}, ['Sheet1']
        elif ext in ['.xlsx', '.xls']:
            excel_file = pd.ExcelFile(file_path)
            sheet_names = excel_file.sheet_names
            data_dict = {}
            for sheet in sheet_names:
                data_dict[sheet] = pd.read_excel(
                    file_path, sheet_name=sheet, dtype=str, keep_default_na=False
                )
            return data_dict, sheet_names
        else:
            raise ValueError(f"不支持的文件格式: {ext}")

    @classmethod
    def write_file(
        cls,
        file_path: str,
        data_dict: Dict[str, pd.DataFrame],
        sheet_names: Optional[List[str]] = None
    ) -> None:
        """
        写入Excel或CSV文件
        
        Args:
            file_path: 输出文件路径
            data_dict: 工作表数据字典
            sheet_names: 工作表名称列表（可选）
        """
        file_path = Path(file_path)
        ext = file_path.suffix.lower()
        file_path.parent.mkdir(parents=True, exist_ok=True)

        if ext == '.csv':
            if len(data_dict) > 1:
                raise ValueError("CSV文件不支持多个工作表")
            df = list(data_dict.values())[0]
            df.to_csv(file_path, index=False, encoding='utf-8-sig')
        elif ext in ['.xlsx', '.xls']:
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                for idx, (sheet_name, df) in enumerate(data_dict.items()):
                    if sheet_names and idx < len(sheet_names):
                        sheet_name = sheet_names[idx]
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
        else:
            raise ValueError(f"不支持的文件格式: {ext}")

    @classmethod
    def get_columns(cls, df: pd.DataFrame) -> List[str]:
        """获取DataFrame的列名"""
        return df.columns.tolist()

    @classmethod
    def get_row_count(cls, df: pd.DataFrame) -> int:
        """获取DataFrame的行数"""
        return len(df)

    @classmethod
    def validate_structure(
        cls,
        original_dict: Dict[str, pd.DataFrame],
        desensitized_dict: Dict[str, pd.DataFrame]
    ) -> bool:
        """
        验证脱敏后文件结构是否与原文件一致
        
        Args:
            original_dict: 原始数据字典
            desensitized_dict: 脱敏后数据字典
        
        Returns:
            结构是否一致
        """
        if len(original_dict) != len(desensitized_dict):
            return False

        for sheet_name in original_dict:
            if sheet_name not in desensitized_dict:
                return False

            original_df = original_dict[sheet_name]
            desensitized_df = desensitized_dict[sheet_name]

            if list(original_df.columns) != list(desensitized_df.columns):
                return False

            if len(original_df) != len(desensitized_df):
                return False

        return True

    @classmethod
    def scan_directory(cls, directory: str) -> List[str]:
        """
        扫描目录中的所有支持格式的文件
        
        Args:
            directory: 目录路径
        
        Returns:
            支持格式的文件路径列表
        """
        directory = Path(directory)
        if not directory.exists():
            return []

        files = []
        for ext in cls.SUPPORTED_FORMATS:
            files.extend(directory.glob(f'*{ext}'))
            files.extend(directory.glob(f'*{ext.upper()}'))

        return [str(f) for f in files]
