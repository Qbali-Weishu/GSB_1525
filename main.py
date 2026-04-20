import argparse
import os
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd

from desensitizer import Desensitizer
from file_handler import FileHandler
from mapper import MappingManager


class DataDesensitizer:
    """数据脱敏主类"""

    FIELD_TYPE_MAPPING = {
        '客户名称': 'name',
        '姓名': 'name',
        '银行账号': 'bank_account',
        '银行卡号': 'bank_account',
        '账号': 'bank_account',
        '身份证号': 'id_card',
        '身份证': 'id_card',
        '手机号': 'phone',
        '手机号码': 'phone',
        '电话': 'phone',
        '地址': 'address',
        '详细地址': 'address',
        '住址': 'address',
    }

    def __init__(self):
        self.desensitizer = Desensitizer()
        self.file_handler = FileHandler()

    def detect_sensitive_columns(
        self,
        columns: List[str],
        custom_mapping: Optional[Dict[str, str]] = None
    ) -> Dict[str, str]:
        """
        检测敏感字段列
        
        Args:
            columns: 列名列表
            custom_mapping: 自定义列名到字段类型的映射
        
        Returns:
            {列名: 字段类型}
        """
        sensitive_columns = {}
        mapping = self.FIELD_TYPE_MAPPING.copy()
        
        if custom_mapping:
            mapping.update(custom_mapping)

        for col in columns:
            col_lower = col.lower()
            for key_col, field_type in mapping.items():
                if key_col in col or col in key_col:
                    sensitive_columns[col] = field_type
                    break

        return sensitive_columns

    def process_single_file(
        self,
        input_path: str,
        output_path: str,
        mapping_manager: MappingManager,
        custom_mapping: Optional[Dict[str, str]] = None,
        columns_to_desensitize: Optional[Dict[str, str]] = None
    ) -> Dict:
        """
        处理单个文件
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            mapping_manager: 映射管理器
            custom_mapping: 自定义列名映射
            columns_to_desensitize: 指定要脱敏的列 {列名: 字段类型}
        
        Returns:
            处理结果信息
        """
        input_path = Path(input_path)
        file_name = input_path.name

        print(f"正在处理文件: {file_name}")

        data_dict, sheet_names = self.file_handler.read_file(str(input_path))

        first_sheet = list(data_dict.keys())[0]
        all_columns = self.file_handler.get_columns(data_dict[first_sheet])

        if columns_to_desensitize:
            sensitive_columns = columns_to_desensitize
        else:
            sensitive_columns = self.detect_sensitive_columns(all_columns, custom_mapping)

        if not sensitive_columns:
            print(f"  警告: 未检测到敏感字段，文件将原样复制")

        mapping_manager.add_file_mapping(
            file_name=file_name,
            file_path=str(input_path),
            columns=all_columns,
            sensitive_columns=sensitive_columns
        )

        desensitized_data_dict = {}

        for sheet_name in sheet_names:
            df = data_dict[sheet_name].copy()
            desensitized_df = df.copy()

            for idx, row in df.iterrows():
                for col_name, field_type in sensitive_columns.items():
                    if col_name in df.columns:
                        original_value = row[col_name]
                        
                        desensitized_value, mapping = self.desensitizer.desensitize_field(
                            field_type, original_value
                        )
                        
                        desensitized_df.at[idx, col_name] = desensitized_value

                        if mapping:
                            mapping_manager.add_field_mapping(
                                file_name=file_name,
                                sheet_name=sheet_name,
                                row_index=idx,
                                column_name=col_name,
                                original_value=mapping['original'],
                                desensitized_value=mapping['desensitized'],
                                field_type=mapping['type']
                            )

            desensitized_data_dict[sheet_name] = desensitized_df

        self.file_handler.write_file(output_path, desensitized_data_dict, sheet_names)

        is_valid = self.file_handler.validate_structure(data_dict, desensitized_data_dict)

        result = {
            'file_name': file_name,
            'input_path': str(input_path),
            'output_path': output_path,
            'sensitive_columns': sensitive_columns,
            'sheets_count': len(sheet_names),
            'structure_valid': is_valid,
            'success': True
        }

        print(f"  处理完成: {output_path}")
        print(f"  敏感字段: {list(sensitive_columns.keys())}")
        print(f"  结构验证: {'通过' if is_valid else '失败'}")

        return result

    def process_files(
        self,
        input_files: List[str],
        output_dir: str,
        mapping_file: Optional[str] = None,
        custom_mapping: Optional[Dict[str, str]] = None,
        columns_to_desensitize: Optional[Dict[str, str]] = None
    ) -> List[Dict]:
        """
        批量处理多个文件
        
        Args:
            input_files: 输入文件路径列表
            output_dir: 输出目录
            mapping_file: 映射文件输出路径（可选）
            custom_mapping: 自定义列名映射
            columns_to_desensitize: 指定要脱敏的列
        
        Returns:
            处理结果列表
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        mapping_manager = MappingManager()
        results = []

        for input_path in input_files:
            input_path = Path(input_path)
            
            if not self.file_handler.is_supported_format(str(input_path)):
                print(f"跳过不支持的文件: {input_path.name}")
                continue

            output_path = output_dir / f"desensitized_{input_path.name}"

            try:
                result = self.process_single_file(
                    str(input_path),
                    str(output_path),
                    mapping_manager,
                    custom_mapping,
                    columns_to_desensitize
                )
                results.append(result)
            except Exception as e:
                print(f"处理文件 {input_path.name} 时出错: {str(e)}")
                results.append({
                    'file_name': input_path.name,
                    'success': False,
                    'error': str(e)
                })

        if mapping_file:
            mapping_manager.save_to_file(mapping_file)
            print(f"映射文件已保存: {mapping_file}")

        return results

    @classmethod
    def restore_data(
        cls,
        desensitized_file: str,
        mapping_file: str,
        output_file: str,
        file_name: Optional[str] = None
    ) -> bool:
        """
        从映射文件还原数据
        
        Args:
            desensitized_file: 脱敏后的文件路径
            mapping_file: 映射文件路径
            output_file: 还原后输出文件路径
            file_name: 指定还原哪个文件的映射（如果映射文件包含多个文件）
        
        Returns:
            是否成功
        """
        try:
            mapping_manager = MappingManager.load_from_file(mapping_file)
            
            file_names = mapping_manager.get_file_names()
            if not file_names:
                print("映射文件中没有文件信息")
                return False

            if file_name and file_name not in file_names:
                print(f"指定的文件名 {file_name} 不存在于映射中")
                return False

            target_file_name = file_name if file_name else file_names[0]

            data_dict, sheet_names = FileHandler.read_file(desensitized_file)
            restored_data_dict = {}

            for sheet_name in sheet_names:
                df = data_dict[sheet_name].copy()
                restored_df = df.copy()

                sensitive_columns = mapping_manager.get_sensitive_columns(target_file_name)

                for idx, row in df.iterrows():
                    for col_name in sensitive_columns.keys():
                        if col_name in df.columns:
                            original_value = mapping_manager.get_original_value(
                                target_file_name, sheet_name, idx, col_name
                            )
                            if original_value is not None:
                                restored_df.at[idx, col_name] = original_value

                restored_data_dict[sheet_name] = restored_df

            FileHandler.write_file(output_file, restored_data_dict, sheet_names)
            print(f"数据已还原到: {output_file}")
            return True

        except Exception as e:
            print(f"还原数据时出错: {str(e)}")
            return False


def main():
    parser = argparse.ArgumentParser(description='数据脱敏工具')
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    desensitize_parser = subparsers.add_parser('desensitize', help='脱敏文件')
    desensitize_parser.add_argument('-i', '--input', required=True, help='输入文件或目录')
    desensitize_parser.add_argument('-o', '--output', required=True, help='输出目录')
    desensitize_parser.add_argument('-m', '--mapping', help='映射文件输出路径')
    desensitize_parser.add_argument('-c', '--columns', help='指定脱敏列，格式: 列名1:类型1,列名2:类型2')
    
    restore_parser = subparsers.add_parser('restore', help='还原文件')
    restore_parser.add_argument('-i', '--input', required=True, help='脱敏后的文件')
    restore_parser.add_argument('-m', '--mapping', required=True, help='映射文件')
    restore_parser.add_argument('-o', '--output', required=True, help='输出文件')
    restore_parser.add_argument('-f', '--file-name', help='指定映射中的文件名')

    args = parser.parse_args()

    desensitizer = DataDesensitizer()

    if args.command == 'desensitize':
        input_path = Path(args.input)
        
        if input_path.is_file():
            input_files = [str(input_path)]
        elif input_path.is_dir():
            input_files = FileHandler.scan_directory(str(input_path))
            if not input_files:
                print(f"目录 {args.input} 中没有找到支持的文件")
                return
        else:
            print(f"输入路径不存在: {args.input}")
            return

        custom_mapping = None
        columns_to_desensitize = None

        if args.columns:
            columns_to_desensitize = {}
            for item in args.columns.split(','):
                if ':' in item:
                    col, field_type = item.split(':', 1)
                    columns_to_desensitize[col.strip()] = field_type.strip()

        mapping_file = args.mapping
        if not mapping_file:
            mapping_file = str(Path(args.output) / 'mapping.json')

        results = desensitizer.process_files(
            input_files=input_files,
            output_dir=args.output,
            mapping_file=mapping_file,
            custom_mapping=custom_mapping,
            columns_to_desensitize=columns_to_desensitize
        )

        success_count = sum(1 for r in results if r.get('success', False))
        print(f"\n处理完成: 成功 {success_count}/{len(results)} 个文件")

    elif args.command == 'restore':
        success = DataDesensitizer.restore_data(
            desensitized_file=args.input,
            mapping_file=args.mapping,
            output_file=args.output,
            file_name=args.file_name
        )
        if success:
            print("还原成功")
        else:
            print("还原失败")


if __name__ == '__main__':
    main()
