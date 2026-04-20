import argparse
import os
import sys
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import warnings

import pandas as pd

from desensitizer import Desensitizer, FieldMapping
from file_handler import FileHandler
from mapper import MappingManager


warnings.filterwarnings('ignore')


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class DataDesensitizer:
    """数据脱敏主类 - 优化版"""

    FIELD_TYPE_MAPPING = {
        '客户名称': 'name',
        '客户姓名': 'name',
        '姓名': 'name',
        '名称': 'name',
        '银行账号': 'bank_account',
        '银行卡号': 'bank_account',
        '账号': 'bank_account',
        '账户': 'bank_account',
        '卡号': 'bank_account',
        '身份证号': 'id_card',
        '身份证号码': 'id_card',
        '身份证': 'id_card',
        '证件号': 'id_card',
        '手机号': 'phone',
        '手机号码': 'phone',
        '电话': 'phone',
        '联系电话': 'phone',
        '电话号码': 'phone',
        '地址': 'address',
        '详细地址': 'address',
        '住址': 'address',
        '居住地址': 'address',
        '通讯地址': 'address',
    }

    def __init__(
        self,
        num_workers: int = 4,
        fail_on_error: bool = False,
        verbose: bool = False
    ):
        self.desensitizer = Desensitizer()
        self.file_handler = FileHandler()
        self.num_workers = num_workers
        self.fail_on_error = fail_on_error
        self.verbose = verbose
        
        if verbose:
            logger.setLevel(logging.DEBUG)

    def detect_sensitive_columns(
        self,
        columns: List[str],
        custom_mapping: Optional[Dict[str, str]] = None,
        explicit_columns: Optional[Dict[str, str]] = None
    ) -> Dict[str, str]:
        """
        检测敏感字段列
        
        Args:
            columns: 列名列表
            custom_mapping: 自定义列名到字段类型的映射（追加到默认映射）
            explicit_columns: 明确指定要脱敏的列（覆盖自动检测）
        
        Returns:
            {列名: 字段类型}
        """
        if explicit_columns:
            logger.info(f"使用显式指定的敏感列: {explicit_columns}")
            return explicit_columns.copy()
        
        sensitive_columns = {}
        mapping = self.FIELD_TYPE_MAPPING.copy()
        
        if custom_mapping:
            mapping.update(custom_mapping)
            logger.info(f"已添加自定义列映射: {custom_mapping}")

        for col in columns:
            col_lower = col.lower()
            col_stripped = col.strip()
            
            for key_col, field_type in mapping.items():
                if key_col in col_stripped or col_stripped in key_col:
                    sensitive_columns[col] = field_type
                    break
                
                key_lower = key_col.lower()
                if key_lower in col_lower:
                    sensitive_columns[col] = field_type
                    break

        logger.info(f"自动检测到敏感列: {sensitive_columns}")
        return sensitive_columns

    def _desensitize_dataframe_vectorized(
        self,
        df: pd.DataFrame,
        sensitive_columns: Dict[str, str]
    ) -> Tuple[pd.DataFrame, List[FieldMapping]]:
        """
        使用向量化操作脱敏DataFrame（性能优化）
        
        Args:
            df: 原始DataFrame
            sensitive_columns: 敏感列映射 {列名: 字段类型}
        
        Returns:
            Tuple[脱敏后的DataFrame, 映射列表]
        """
        result_df = df.copy()
        all_mappings: List[FieldMapping] = []
        
        for col_name, field_type in sensitive_columns.items():
            if col_name not in df.columns:
                logger.warning(f"列 {col_name} 不存在于DataFrame中，跳过")
                continue
            
            desensitized_values = []
            col_mappings: Dict[str, FieldMapping] = {}
            
            unique_values = df[col_name].unique()
            
            for val in unique_values:
                if pd.isna(val) or val == '' or val is None:
                    continue
                    
                desensitized, mapping = self.desensitizer.desensitize_field(
                    field_type, val
                )
                
                if mapping:
                    col_mappings[str(val)] = mapping
                    all_mappings.append(mapping)
            
            def apply_mapping(val):
                if pd.isna(val) or val == '' or val is None:
                    return val
                val_str = str(val)
                if val_str in col_mappings:
                    return col_mappings[val_str].desensitized
                return val
            
            result_df[col_name] = df[col_name].apply(apply_mapping)
            
            unique_count = len(col_mappings)
            total_count = len(df)
            logger.debug(f"列 {col_name}: {total_count} 行, 唯一值 {unique_count} 个")

        return result_df, all_mappings

    def process_single_file(
        self,
        input_path: str,
        output_path: str,
        mapping_manager: MappingManager,
        custom_mapping: Optional[Dict[str, str]] = None,
        columns_to_desensitize: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        处理单个文件
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            mapping_manager: 映射管理器
            custom_mapping: 自定义列名映射
            columns_to_desensitize: 显式指定要脱敏的列
        
        Returns:
            处理结果信息
        """
        input_path = Path(input_path)
        file_name = input_path.name
        
        logger.info(f"正在处理文件: {file_name}")
        start_time = datetime.now()

        try:
            data_dict, sheet_names = self.file_handler.read_file(str(input_path))
            
            logger.info(f"文件包含 {len(sheet_names)} 个工作表: {sheet_names}")
            
            desensitized_data_dict = {}
            file_sensitive_columns = {}
            
            for sheet_name in sheet_names:
                df = data_dict[sheet_name]
                columns = self.file_handler.get_columns(df)
                row_count = self.file_handler.get_row_count(df)
                
                logger.info(f"处理工作表 '{sheet_name}': {row_count} 行, {len(columns)} 列")
                
                sensitive_columns = self.detect_sensitive_columns(
                    columns,
                    custom_mapping=custom_mapping,
                    explicit_columns=columns_to_desensitize
                )
                
                file_sensitive_columns.update(sensitive_columns)
                
                if not sensitive_columns:
                    logger.warning(f"工作表 '{sheet_name}' 未检测到敏感字段，将原样保留")
                    desensitized_data_dict[sheet_name] = df.copy()
                    continue
                
                desensitized_df, mappings = self._desensitize_dataframe_vectorized(
                    df, sensitive_columns
                )
                
                desensitized_data_dict[sheet_name] = desensitized_df
                
                mapping_manager.add_mappings_batch(mappings)
                
                unique_mappings = len(set(m.hash_key for m in mappings))
                logger.info(f"工作表 '{sheet_name}' 处理完成，生成 {unique_mappings} 个唯一映射")

            mapping_manager.register_file(
                file_name=file_name,
                file_path=str(input_path),
                columns=list(data_dict[list(data_dict.keys())[0]].columns),
                sensitive_columns=file_sensitive_columns
            )

            self.file_handler.write_file(output_path, desensitized_data_dict, sheet_names)

            is_valid = self.file_handler.validate_structure(data_dict, desensitized_data_dict)
            
            if not is_valid:
                error_msg = f"文件 {file_name} 结构验证失败"
                mapping_manager._add_error(error_msg)
                if self.fail_on_error:
                    raise ValueError(error_msg)

            elapsed = (datetime.now() - start_time).total_seconds()
            
            result = {
                'file_name': file_name,
                'input_path': str(input_path),
                'output_path': output_path,
                'sensitive_columns': file_sensitive_columns,
                'sheets_count': len(sheet_names),
                'structure_valid': is_valid,
                'success': True,
                'elapsed_seconds': round(elapsed, 2)
            }

            logger.info(f"文件处理完成: {file_name}")
            logger.info(f"  输出路径: {output_path}")
            logger.info(f"  敏感字段: {list(file_sensitive_columns.keys())}")
            logger.info(f"  结构验证: {'通过' if is_valid else '失败'}")
            logger.info(f"  耗时: {elapsed:.2f}秒")

            return result

        except Exception as e:
            elapsed = (datetime.now() - start_time).total_seconds()
            error_msg = f"处理文件 {file_name} 时出错: {str(e)}"
            
            logger.error(error_msg)
            import traceback
            logger.error(traceback.format_exc())
            
            mapping_manager._add_error(error_msg, {'file': file_name})
            
            if self.fail_on_error:
                raise
            
            return {
                'file_name': file_name,
                'input_path': str(input_path),
                'success': False,
                'error': str(e),
                'elapsed_seconds': round(elapsed, 2)
            }

    def process_files(
        self,
        input_files: List[str],
        output_dir: str,
        mapping_file: Optional[str] = None,
        custom_mapping: Optional[Dict[str, str]] = None,
        columns_to_desensitize: Optional[Dict[str, str]] = None
    ) -> List[Dict[str, Any]]:
        """
        批量处理多个文件（支持并行）
        
        Args:
            input_files: 输入文件路径列表
            output_dir: 输出目录
            mapping_file: 映射文件输出路径
            custom_mapping: 自定义列名映射
            columns_to_desensitize: 显式指定要脱敏的列
        
        Returns:
            处理结果列表
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        mapping_manager = MappingManager()
        results = []
        
        supported_files = []
        for input_path in input_files:
            if self.file_handler.is_supported_format(input_path):
                supported_files.append(input_path)
            else:
                logger.warning(f"跳过不支持的文件: {Path(input_path).name}")
                results.append({
                    'file_name': Path(input_path).name,
                    'success': False,
                    'error': '不支持的文件格式',
                    'skipped': True
                })

        if not supported_files:
            logger.warning("没有找到支持的文件")
            return results

        logger.info(f"开始处理 {len(supported_files)} 个文件，使用 {self.num_workers} 个工作线程")
        
        global_start_time = datetime.now()

        if self.num_workers > 1 and len(supported_files) > 1:
            with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
                future_to_file = {}
                
                for input_path in supported_files:
                    input_path_obj = Path(input_path)
                    output_path = str(output_dir / f"desensitized_{input_path_obj.name}")
                    
                    future = executor.submit(
                        self.process_single_file,
                        input_path,
                        output_path,
                        mapping_manager,
                        custom_mapping,
                        columns_to_desensitize
                    )
                    future_to_file[future] = input_path
                
                for future in as_completed(future_to_file):
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        input_path = future_to_file[future]
                        logger.error(f"文件 {Path(input_path).name} 处理失败: {e}")
                        results.append({
                            'file_name': Path(input_path).name,
                            'input_path': input_path,
                            'success': False,
                            'error': str(e)
                        })
        else:
            for input_path in supported_files:
                input_path_obj = Path(input_path)
                output_path = str(output_dir / f"desensitized_{input_path_obj.name}")
                
                result = self.process_single_file(
                    input_path,
                    output_path,
                    mapping_manager,
                    custom_mapping,
                    columns_to_desensitize
                )
                results.append(result)

        if mapping_file:
            mapping_manager.save_to_file(mapping_file)
            logger.info(f"映射文件已保存: {mapping_file}")
        else:
            default_mapping_file = str(output_dir / 'mapping.json')
            mapping_manager.save_to_file(default_mapping_file)
            logger.info(f"映射文件已保存到默认位置: {default_mapping_file}")

        global_elapsed = (datetime.now() - global_start_time).total_seconds()
        success_count = sum(1 for r in results if r.get('success', False))
        error_count = sum(1 for r in results if not r.get('success', False) and not r.get('skipped', False))
        
        stats = mapping_manager.get_stats()
        
        logger.info("=" * 60)
        logger.info("批量处理完成")
        logger.info(f"  总文件数: {len(results)}")
        logger.info(f"  成功: {success_count}")
        logger.info(f"  失败: {error_count}")
        logger.info(f"  唯一映射数: {stats['total_mappings']}")
        logger.info(f"  总耗时: {global_elapsed:.2f}秒")
        logger.info("=" * 60)

        return results

    @classmethod
    def restore_data(
        cls,
        desensitized_file: str,
        mapping_file: str,
        output_file: str,
        file_name: Optional[str] = None,
        fail_on_missing: bool = False
    ) -> Dict[str, Any]:
        """
        从映射文件还原数据
        
        Args:
            desensitized_file: 脱敏后的文件路径
            mapping_file: 映射文件路径
            output_file: 还原后输出文件路径
            file_name: 指定映射中的文件名（可选）
            fail_on_missing: 找不到映射时是否失败
        
        Returns:
            还原结果信息
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"开始还原数据: {desensitized_file}")
            
            mapping_manager = MappingManager.load_from_file(mapping_file)
            
            file_names = mapping_manager.get_file_names()
            if not file_names:
                error_msg = "映射文件中没有文件信息"
                logger.error(error_msg)
                return {'success': False, 'error': error_msg}

            target_file_name = file_name if file_name else file_names[0]
            
            if target_file_name not in file_names:
                error_msg = f"指定的文件名 {target_file_name} 不存在于映射中"
                logger.error(error_msg)
                return {'success': False, 'error': error_msg}

            data_dict, sheet_names = FileHandler.read_file(desensitized_file)
            restored_data_dict = {}
            
            sensitive_columns = mapping_manager.get_sensitive_columns(target_file_name)
            logger.info(f"需要还原的敏感列: {list(sensitive_columns.keys())}")

            for sheet_name in sheet_names:
                df = data_dict[sheet_name].copy()
                restored_df = df.copy()

                for col_name, field_type in sensitive_columns.items():
                    if col_name in df.columns:
                        logger.info(f"还原列: {col_name} (类型: {field_type})")
                        restored_df[col_name] = mapping_manager.restore_series(
                            df[col_name],
                            field_type,
                            warn_on_missing=not fail_on_missing
                        )

                restored_data_dict[sheet_name] = restored_df

            FileHandler.write_file(output_file, restored_data_dict, sheet_names)
            
            elapsed = (datetime.now() - start_time).total_seconds()
            
            stats = mapping_manager.get_stats()
            warnings_count = len(mapping_manager.get_warnings())
            
            logger.info(f"数据还原完成: {output_file}")
            logger.info(f"  耗时: {elapsed:.2f}秒")
            logger.info(f"  警告数: {warnings_count}")

            return {
                'success': True,
                'input_file': desensitized_file,
                'mapping_file': mapping_file,
                'output_file': output_file,
                'elapsed_seconds': round(elapsed, 2),
                'warnings_count': warnings_count
            }

        except Exception as e:
            elapsed = (datetime.now() - start_time).total_seconds()
            error_msg = f"还原数据时出错: {str(e)}"
            
            logger.error(error_msg)
            import traceback
            logger.error(traceback.format_exc())

            return {
                'success': False,
                'error': str(e),
                'elapsed_seconds': round(elapsed, 2)
            }


def parse_columns_arg(arg_str: str) -> Dict[str, str]:
    """
    解析命令行的columns参数
    
    格式: 列名1:类型1,列名2:类型2
    类型: name, phone, id_card, bank_account, address
    """
    if not arg_str:
        return {}
    
    result = {}
    for item in arg_str.split(','):
        item = item.strip()
        if ':' in item:
            col, field_type = item.split(':', 1)
            result[col.strip()] = field_type.strip().lower()
        else:
            logger.warning(f"忽略无效的列定义: {item}")
    
    return result


def parse_custom_mapping_arg(arg_str: str) -> Dict[str, str]:
    """
    解析自定义列名映射参数
    
    格式: 关键字1:类型1,关键字2:类型2
    """
    return parse_columns_arg(arg_str)


def main():
    parser = argparse.ArgumentParser(
        description='数据脱敏工具 v2.0',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 脱敏单个文件
  python3 main.py desensitize -i data.xlsx -o output/
  
  # 批量处理目录
  python3 main.py desensitize -i ./input_dir -o ./output_dir -w 8
  
  # 指定要脱敏的列
  python3 main.py desensitize -i data.csv -o output/ -c "客户姓名:name,联系电话:phone"
  
  # 添加自定义列名映射
  python3 main.py desensitize -i data.xlsx -o output/ --custom "用户姓名:name,联系方式:phone"
  
  # 还原数据
  python3 main.py restore -i desensitized_data.xlsx -m mapping.json -o restored_data.xlsx
        '''
    )
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    desensitize_parser = subparsers.add_parser('desensitize', help='脱敏文件')
    desensitize_parser.add_argument('-i', '--input', required=True, help='输入文件或目录路径')
    desensitize_parser.add_argument('-o', '--output', required=True, help='输出目录路径')
    desensitize_parser.add_argument('-m', '--mapping', help='映射文件输出路径（默认: output/mapping.json）')
    desensitize_parser.add_argument('-c', '--columns', help='指定要脱敏的列，格式: 列名1:类型1,列名2:类型2')
    desensitize_parser.add_argument('--custom', help='自定义列名映射，格式: 关键字1:类型1,关键字2:类型2')
    desensitize_parser.add_argument('-w', '--workers', type=int, default=4, help='并行工作线程数（默认: 4）')
    desensitize_parser.add_argument('--fail-on-error', action='store_true', help='遇到错误时立即停止')
    desensitize_parser.add_argument('-v', '--verbose', action='store_true', help='显示详细日志')
    
    restore_parser = subparsers.add_parser('restore', help='还原文件')
    restore_parser.add_argument('-i', '--input', required=True, help='脱敏后的文件路径')
    restore_parser.add_argument('-m', '--mapping', required=True, help='映射文件路径')
    restore_parser.add_argument('-o', '--output', required=True, help='还原后输出文件路径')
    restore_parser.add_argument('-f', '--file-name', help='指定映射中的文件名（可选）')
    restore_parser.add_argument('--fail-on-missing', action='store_true', help='找不到映射时失败')
    restore_parser.add_argument('-v', '--verbose', action='store_true', help='显示详细日志')

    args = parser.parse_args()

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    if args.command == 'desensitize':
        input_path = Path(args.input)
        
        if input_path.is_file():
            input_files = [str(input_path)]
        elif input_path.is_dir():
            input_files = FileHandler.scan_directory(str(input_path))
            if not input_files:
                logger.error(f"目录 {args.input} 中没有找到支持的文件")
                sys.exit(1)
        else:
            logger.error(f"输入路径不存在: {args.input}")
            sys.exit(1)

        columns_to_desensitize = parse_columns_arg(args.columns) if args.columns else None
        custom_mapping = parse_custom_mapping_arg(args.custom) if args.custom else None

        desensitizer = DataDesensitizer(
            num_workers=args.workers,
            fail_on_error=args.fail_on_error,
            verbose=args.verbose
        )

        results = desensitizer.process_files(
            input_files=input_files,
            output_dir=args.output,
            mapping_file=args.mapping,
            custom_mapping=custom_mapping,
            columns_to_desensitize=columns_to_desensitize
        )

        success_count = sum(1 for r in results if r.get('success', False))
        total_count = len(results)
        
        if success_count < total_count:
            sys.exit(1)
        sys.exit(0)

    elif args.command == 'restore':
        result = DataDesensitizer.restore_data(
            desensitized_file=args.input,
            mapping_file=args.mapping,
            output_file=args.output,
            file_name=args.file_name,
            fail_on_missing=args.fail_on_missing
        )
        
        if result['success']:
            sys.exit(0)
        else:
            sys.exit(1)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
