#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IRYS空投查询API - 生产环境版本
适用于宝塔面板部署
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import pymysql
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

# 生产环境配置
app.config['DEBUG'] = False
app.config['JSON_AS_ASCII'] = False  # 支持中文JSON响应

# 数据库配置 - 使用环境变量或配置文件
try:
    from config import DB_CONFIG
except ImportError:
    # 如果没有config.py，使用环境变量
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),  # 从环境变量获取
        'database': os.getenv('DB_NAME', 'airdrop_users'),
        'charset': 'utf8mb4',
        'autocommit': True
    }

def get_db_connection():
    """获取数据库连接"""
    try:
        return pymysql.connect(**DB_CONFIG)
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return None

@app.route('/test_wallet', methods=['GET'])
def test_wallet():
    """测试钱包查询接口"""
    try:
        db = get_db_connection()
        if not db:
            return jsonify({'error': '数据库连接失败'})
        
        with db.cursor() as cursor:
            # 获取表中的前10条数据
            cursor.execute("SELECT `Galxe-address`, `Galxe-airdrop` FROM `galxe-leaderboard` LIMIT 10")
            sample_data = cursor.fetchall()
            
            # 测试查询第一条数据
            if sample_data:
                test_address = sample_data[0][0]
                cursor.execute("SELECT `Galxe-airdrop` FROM `galxe-leaderboard` WHERE LOWER(`Galxe-address`) = %s", (test_address.lower(),))
                exact_result = cursor.fetchone()
                
                cursor.execute("SELECT `Galxe-airdrop` FROM `galxe-leaderboard` WHERE LOWER(`Galxe-address`) LIKE %s LIMIT 1", (f"%{test_address.lower()}%",))
                like_result = cursor.fetchone()
            
            return jsonify({
                'status': 'success',
                'sample_data': sample_data,
                'test_address': test_address if sample_data else None,
                'exact_match': exact_result[0] if exact_result else None,
                'like_match': like_result[0] if like_result else None
            })
        
    except Exception as e:
        return jsonify({'error': f'测试失败: {str(e)}'})

@app.route('/debug', methods=['GET'])
def debug_database():
    """数据库诊断接口"""
    try:
        db = get_db_connection()
        if not db:
            return jsonify({
                'status': 'error',
                'message': '数据库连接失败',
                'config': {k: v if k != 'password' else '***' for k, v in DB_CONFIG.items()}
            })
        
        with db.cursor() as cursor:
            # 检查数据库
            cursor.execute("SELECT DATABASE()")
            current_db = cursor.fetchone()
            
            # 检查表
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            table_info = {}
            
            for table in tables:
                table_name = table[0]
                cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
                count = cursor.fetchone()[0]
                
                # 获取样本数据
                cursor.execute(f"SELECT * FROM `{table_name}` LIMIT 2")
                sample = cursor.fetchall()
                
                table_info[table_name] = {
                    'count': count,
                    'sample': sample
                }
        
        db.close()
        
        return jsonify({
            'status': 'success',
            'database': current_db[0] if current_db else None,
            'tables': table_info,
            'config': {k: v if k != 'password' else '***' for k, v in DB_CONFIG.items()}
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'诊断失败: {str(e)}',
            'config': {k: v if k != 'password' else '***' for k, v in DB_CONFIG.items()}
        })

@app.route('/', methods=['GET'])
def index():
    """首页接口"""
    return jsonify({
        'status': 'success',
        'message': 'IRYS空投查询API运行正常',
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'endpoints': [
            '/check_twitter - Twitter查询',
            '/check_discord - Discord查询', 
            '/check_wallet - 钱包地址查询'
        ]
    })

@app.route('/check_twitter', methods=['POST'])
def check_twitter():
    """Twitter空投查询"""
    try:
        data = request.get_json()
        if not data or 'twitter' not in data:
            return jsonify({'error': '请提供twitter参数'}), 400
            
        username = data.get('twitter', '').strip().lower()
        if not username:
            return jsonify({'error': 'Twitter用户名不能为空'}), 400
            
        db = get_db_connection()
        if not db:
            return jsonify({'error': '数据库连接失败'}), 500
            
        try:
            with db.cursor() as cursor:
                # 先尝试精确匹配
                sql = "SELECT `x-airdrop` FROM kaito WHERE LOWER(`x-name`) = %s"
                cursor.execute(sql, (username,))
                result = cursor.fetchone()
                
                # 如果精确匹配失败，尝试模糊匹配
                if not result:
                    sql = "SELECT `x-airdrop` FROM kaito WHERE LOWER(`x-name`) LIKE %s LIMIT 1"
                    cursor.execute(sql, (f"%{username}%",))
                    result = cursor.fetchone()
                
                if result:
                    return jsonify({
                        'found': True, 
                        'amount': result[0],
                        'username': username,
                        'type': 'twitter'
                    })
                else:
                    return jsonify({
                        'found': False,
                        'amount': 0,
                        'username': username,
                        'type': 'twitter'
                    })
        finally:
            db.close()
            
    except Exception as e:
        print(f"Twitter查询错误: {e}")
        return jsonify({'error': '查询失败，请稍后重试'}), 500

@app.route('/check_discord', methods=['POST'])
def check_discord():
    """Discord空投查询"""
    try:
        data = request.get_json()
        if not data or 'discord' not in data:
            return jsonify({'error': '请提供discord参数'}), 400
            
        discord_id = data.get('discord', '').strip().lower()
        if not discord_id:
            return jsonify({'error': 'Discord用户名不能为空'}), 400
            
        db = get_db_connection()
        if not db:
            return jsonify({'error': '数据库连接失败'}), 500
            
        try:
            with db.cursor() as cursor:
                # 先模糊搜索dc-name字段
                sql = "SELECT `dc-airdrop` FROM discord WHERE LOWER(`dc-name`) LIKE %s LIMIT 1"
                cursor.execute(sql, (f"%{discord_id}%",))
                result = cursor.fetchone()
                
                if result:
                    return jsonify({
                        'found': True, 
                        'amount': result[0],
                        'username': discord_id,
                        'type': 'discord'
                    })
                else:
                    # 没有匹配到，查not-have-airdrop的安慰奖
                    cursor.execute("SELECT `dc-airdrop` FROM discord WHERE `dc-name` = 'not-have-airdrop' LIMIT 1")
                    consolation = cursor.fetchone()
                    
                    if consolation:
                        return jsonify({
                            'found': False, 
                            'amount': consolation[0],
                            'username': discord_id,
                            'type': 'discord',
                            'message': '未找到记录，获得安慰奖'
                        })
                    else:
                        return jsonify({
                            'found': False, 
                            'amount': 0,
                            'username': discord_id,
                            'type': 'discord'
                        })
        finally:
            db.close()
            
    except Exception as e:
        print(f"Discord查询错误: {e}")
        return jsonify({'error': '查询失败，请稍后重试'}), 500

@app.route('/check_wallet', methods=['POST'])
def check_wallet():
    """钱包地址空投查询"""
    try:
        data = request.get_json()
        if not data or 'wallet' not in data:
            return jsonify({'error': '请提供wallet参数'}), 400
            
        wallet = data.get('wallet', '').strip().lower()
        if not wallet:
            return jsonify({'error': '钱包地址不能为空'}), 400
            
        db = get_db_connection()
        if not db:
            return jsonify({'error': '数据库连接失败'}), 500
            
        try:
            with db.cursor() as cursor:
                # 先尝试精确匹配
                sql = "SELECT `Galxe-airdrop` FROM `galxe-leaderboard` WHERE LOWER(`Galxe-address`) = %s"
                cursor.execute(sql, (wallet,))
                result = cursor.fetchone()
                
                # 如果精确匹配失败，尝试模糊匹配
                if not result:
                    sql = "SELECT `Galxe-airdrop` FROM `galxe-leaderboard` WHERE LOWER(`Galxe-address`) LIKE %s LIMIT 1"
                    cursor.execute(sql, (f"%{wallet}%",))
                    result = cursor.fetchone()
                
                # 调试信息：查看表中的数据样本
                if not result:
                    cursor.execute("SELECT `Galxe-address`, `Galxe-airdrop` FROM `galxe-leaderboard` LIMIT 5")
                    sample_data = cursor.fetchall()
                    print(f"钱包查询失败，地址: {wallet}，表中样本数据: {sample_data}")
                
                if result:
                    return jsonify({
                        'found': True, 
                        'amount': result[0],
                        'wallet': wallet,
                        'type': 'wallet'
                    })
                else:
                    return jsonify({
                        'found': False, 
                        'amount': 0,
                        'wallet': wallet,
                        'type': 'wallet'
                    })
        finally:
            db.close()
            
    except Exception as e:
        print(f"钱包查询错误: {e}")
        return jsonify({'error': '查询失败，请稍后重试'}), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': '接口不存在'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': '服务器内部错误'}), 500

# WSGI入口点
application = app

if __name__ == '__main__':
    # 开发环境
    app.run(host='0.0.0.0', port=5001, debug=True)
