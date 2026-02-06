from flask import Blueprint, request, jsonify, send_file
from datetime import datetime
from flask_login import login_required, current_user
from models import db
from models.vehicle import Vehicle
from models.maintenance import Maintenance
from models.settings import Settings
from services.excel_service import ExcelService
from services.decision_engine import DecisionEngine
import requests
from config import Config
import json
import os

main = Blueprint('main', __name__)

@main.route('/dashboard')
@login_required
def dashboard():
    total_vehicles = Vehicle.query.count()
    layak_vehicles = Vehicle.query.filter_by(rekomendasi_lelang='Layak Lelang').count()
    
    # Count damaged vehicles
    damaged_vehicles = Vehicle.query.filter(
        (Vehicle.kondisi_saat_ini == 'Rusak Ringan') | 
        (Vehicle.kondisi_saat_ini == 'Rusak Berat')
    ).count()
    
    # Condition distribution for bar chart
    baik_count = Vehicle.query.filter_by(kondisi_saat_ini='Baik').count()
    rusak_ringan_count = Vehicle.query.filter_by(kondisi_saat_ini='Rusak Ringan').count()
    rusak_berat_count = Vehicle.query.filter_by(kondisi_saat_ini='Rusak Berat').count()
    condition_data = {
        "Baik": baik_count,
        "Rusak Ringan": rusak_ringan_count,
        "Rusak Berat": rusak_berat_count
    }
    
    # Chart Data
    # 1. Status Ratio
    status_data = {
        "Layak": layak_vehicles,
        "Tidak Layak": total_vehicles - layak_vehicles
    }
    
    # 2. ML Performance
    ml_metrics = None
    try:
        response = requests.get(f"{Config.ML_SERVICE_URL}/metrics")
        if response.status_code == 200:
            content = response.json()
            ml_metrics = content.get('metrics', {})
    except Exception as e:
        ml_metrics = {"error": str(e)}

    vehicles = Vehicle.query.order_by(Vehicle.created_at.desc()).limit(5).all()
    recent_vehicles = [v.to_dict() if hasattr(v, 'to_dict') else str(v) for v in vehicles]
    
    return jsonify({
        "stats": {
            "total": total_vehicles, 
            "layak": layak_vehicles,
            "damaged": damaged_vehicles
        },
        "condition_data": condition_data,
        "status_ratio": status_data,
        "ml_metrics": ml_metrics,
        "recent_vehicles": recent_vehicles
    }), 200

@main.route('/vehicle/<int:id>', methods=['GET'])
@login_required
def get_vehicle(id):
    v = Vehicle.query.get_or_404(id)
    return jsonify(v.to_dict() if hasattr(v, 'to_dict') else {"id": v.id})

@main.route('/vehicle/edit/<int:id>', methods=['POST'])
@login_required
def edit_vehicle(id):
    v = Vehicle.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON data"}), 400
        
    v.plat_no = data.get('plat', v.plat_no)
    v.jenis = data.get('jenis', v.jenis)
    v.merk = data.get('merk', v.merk)
    v.tipe = data.get('tipe', v.tipe)
    v.tahun_perolehan = int(data.get('tahun', v.tahun_perolehan))
    v.harga_perolehan = float(data.get('harga', v.harga_perolehan))
    v.kondisi_saat_ini = data.get('kondisi', v.kondisi_saat_ini)
    v.jarak_tempuh = int(data.get('km', v.jarak_tempuh))
    v.pengguna_saat_ini = data.get('pengguna', v.pengguna_saat_ini)
    v.pejabat = data.get('pejabat', v.pejabat)
    
    de = DecisionEngine()
    de.analyze_vehicle(v)
    
    try:
        db.session.commit()
        return jsonify({"message": "Vehicle updated successfully", "vehicle": v.to_dict() if hasattr(v, 'to_dict') else v.id}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@main.route('/vehicle/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_vehicle(id):
    v = Vehicle.query.get_or_404(id)
    try:
        db.session.delete(v)
        db.session.commit()
        return jsonify({"message": "Vehicle deleted successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@main.route('/vehicles', methods=['GET', 'POST'])
@login_required
def vehicles():
    if request.method == 'POST':
        data = request.get_json()
        if not data:
            return jsonify({"error": "Missing JSON data"}), 400
            
        v = Vehicle(
            plat_no=data.get('plat'),
            jenis=data.get('jenis'),
            merk=data.get('merk'),
            tipe=data.get('tipe'),
            tahun_perolehan=int(data.get('tahun')),
            harga_perolehan=float(data.get('harga')),
            kondisi_saat_ini=data.get('kondisi'),
            jarak_tempuh=int(data.get('km')),
            pengguna_saat_ini=data.get('pengguna'),
            pejabat=data.get('pejabat')
        )
        try:
            db.session.add(v)
            db.session.commit()
            
            de = DecisionEngine()
            de.analyze_vehicle(v)
            db.session.commit()
            
            return jsonify({"message": "Vehicle added successfully", "vehicle": v.to_dict() if hasattr(v, 'to_dict') else v.id}), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500
        
    all_vehicles = Vehicle.query.all()
    results = [v.to_dict() if hasattr(v, 'to_dict') else str(v) for v in all_vehicles]
    return jsonify(results), 200

@main.route('/damaged_vehicles')
@login_required
def damaged_vehicles():
    vehicles = Vehicle.query.filter(
        (Vehicle.kondisi_saat_ini == 'Rusak Ringan') | 
        (Vehicle.kondisi_saat_ini == 'Rusak Berat')
    ).all()
    results = [v.to_dict() if hasattr(v, 'to_dict') else str(v) for v in vehicles]
    return jsonify(results), 200

@main.route('/maintenance/<int:id>', methods=['POST'])
@login_required
def add_maintenance(id):
    from models.damage import Damage
    v = Vehicle.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON data"}), 400
        
    damage_id = data.get('damage_id')
    jenis = data.get('jenis')
    
    damage_record = None
    if damage_id:
        damage_record = Damage.query.get(damage_id)
        if damage_record:
            damage_record.status = 'Selesai'
            if not jenis:
                jenis = f"Perbaikan: {damage_record.deskripsi}"
    
    if not jenis:
        jenis = "Perawatan Rutin / Umum"

    biaya = float(data.get('biaya', 0))
    m = Maintenance(
        vehicle_id=id,
        damage_id=damage_record.id if damage_record else None,
        jenis_perawatan=jenis,
        biaya=biaya,
        keterangan=data.get('keterangan')
    )
    db.session.add(m)
    
    de = DecisionEngine()
    de.analyze_vehicle(v)
    
    try:
        db.session.commit()
        return jsonify({"message": "Maintenance added successfully"}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@main.route('/damage/<int:id>', methods=['POST'])
@login_required
def add_damage(id):
    from models.damage import Damage
    v = Vehicle.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON data"}), 400
        
    try:
        d = Damage(
            vehicle_id=id,
            tanggal=datetime.strptime(data.get('tanggal'), '%Y-%m-%d').date() if data.get('tanggal') else datetime.today().date(),
            deskripsi=data.get('deskripsi'),
            tingkat_kerusakan=data.get('tingkat'), # Ringan, Sedang, Berat
            biaya_perbaikan=float(data.get('biaya') or 0),
            pelapor=data.get('pelapor'),
            status='Belum Diperbaiki'
        )
        db.session.add(d)
        
        de = DecisionEngine()
        de.analyze_vehicle(v)
        
        db.session.commit()
        return jsonify({"message": "Damage reported successfully"}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@main.route('/usage/<int:id>', methods=['POST'])
@login_required
def add_usage(id):
    from models.usage import UsageHistory
    v = Vehicle.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON data"}), 400
        
    try:
        u = UsageHistory(
            vehicle_id=id,
            tanggal_mulai=datetime.strptime(data.get('tanggal_mulai'), '%Y-%m-%d').date() if data.get('tanggal_mulai') else datetime.today().date(),
            driver_name=data.get('driver'),
            pejabat_name=data.get('pejabat'),
            jabatan=data.get('jabatan'),
            keperluan=data.get('keperluan'),
            tujuan=data.get('tujuan')
        )
        db.session.add(u)
        db.session.commit()
        return jsonify({"message": "Usage recorded successfully"}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@main.route('/import', methods=['POST'])
@login_required
def upload_excel():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    svc = ExcelService()
    success, msg = svc.import_vehicles(file)
    if success:
        de = DecisionEngine()
        vehicles = Vehicle.query.all()
        for v in vehicles:
            de.analyze_vehicle(v)
        db.session.commit()
        return jsonify({"message": msg}), 200
    else:
        return jsonify({"error": msg}), 400

@main.route('/export')
@login_required
def export_excel():
    svc = ExcelService()
    output = svc.export_analysis()
    return send_file(output, download_name='analisis_bmn.xlsx', as_attachment=True)

@main.route('/analyze/all', methods=['POST'])
@login_required
def analyze_all():
    vehicles = Vehicle.query.all()
    de = DecisionEngine()
    count = 0
    for v in vehicles:
        de.analyze_vehicle(v)
        count += 1
    db.session.commit()
    return jsonify({"message": f"{count} vehicles re-analyzed"}), 200

@main.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if current_user.role != 'Admin':
        return jsonify({"error": "Access denied"}), 403
        
    s = Settings.query.first()
    if not s:
        s = Settings()
        db.session.add(s)
        
    if request.method == 'POST':
        data = request.get_json()
        if not data:
            return jsonify({"error": "Missing JSON data"}), 400
        s.max_biaya_perawatan_pct = float(data.get('max_biaya', s.max_biaya_perawatan_pct))
        s.wajib_lelang_kondisi = data.get('kondisi_rusak', s.wajib_lelang_kondisi)
        db.session.commit()
        return jsonify({"message": "Settings updated", "settings": s.to_dict() if hasattr(s, 'to_dict') else str(s)}), 200
        
    return jsonify(s.to_dict() if hasattr(s, 'to_dict') else str(s)), 200

@main.route('/retrain', methods=['POST'])
@login_required
def retrain():
    import pandas as pd
    vehicles = Vehicle.query.all()
    if not vehicles:
        return jsonify({"error": "No data for training"}), 400
    
    data = [v.to_dict() for v in vehicles]
    df = pd.DataFrame(data)
    
    # Mocking target as per original logic
    current_year = datetime.now().year
    df['nilai_pasar_real'] = df['harga_awal'] * (0.85 ** (current_year - df['tahun']))
    df['kondisi_saat_ini'] = df['kondisi']
    df['harga_perolehan'] = df['harga_awal']
    df['tahun_perolehan'] = df['tahun']
    df['jarak_tempuh'] = 10000 
    
    try:
        df_json = df.to_dict(orient='records')
        response = requests.post(f"{Config.ML_SERVICE_URL}/train", json=df_json)
        if response.status_code == 200:
            return jsonify(response.json()), 200
        else:
            return jsonify({"error": f"Training failed: {response.text}"}), response.status_code
    except Exception as e:
        return jsonify({"error": f"Error connecting to ML Service: {str(e)}"}), 500

@main.route('/auction-recommendations')
@login_required
def auction_list():
    vehicles = Vehicle.query.filter_by(rekomendasi_lelang='Layak Lelang').all()
    results = []
    for v in vehicles:
        last_usage = sorted(v.usage_history, key=lambda x: x.tanggal_mulai, reverse=True)
        u = last_usage[0] if last_usage else None
        
        results.append({
            'vehicle': v.to_dict() if hasattr(v, 'to_dict') else v.id,
            'last_usage': {
                'driver': u.driver_name if u else None,
                'pejabat': u.pejabat_name if u else None
            } if u else None
        })
        
    return jsonify(results), 200

@main.route('/vehicle/<int:id>/history')
@login_required
def vehicle_history(id):
    v = Vehicle.query.get_or_404(id)
    timeline = []
    
    for m in v.maintenances:
        timeline.append({
            'date': m.tanggal.isoformat() if hasattr(m.tanggal, 'isoformat') else str(m.tanggal),
            'type': 'Perawatan',
            'summary': m.jenis_perawatan,
            'cost': m.biaya,
            'details': m.keterangan,
            'user': '-'
        })
        
    for d in v.damages:
        timeline.append({
            'date': d.tanggal.isoformat() if hasattr(d.tanggal, 'isoformat') else str(d.tanggal),
            'type': 'Kerusakan',
            'summary': f"{d.tingkat_kerusakan}: {d.deskripsi}",
            'cost': d.biaya_perbaikan,
            'details': f"Status: {d.status}",
            'user': d.pelapor or '-'
        })
        
    for u in v.usage_history:
        timeline.append({
            'date': u.tanggal_mulai.isoformat() if hasattr(u.tanggal_mulai, 'isoformat') else str(u.tanggal_mulai),
            'type': 'Pemakaian',
            'summary': f"Tujuan: {u.tujuan}",
            'cost': 0,
            'details': f"Keperluan: {u.keperluan}",
            'user': f"{u.driver_name} / {u.pejabat_name}"
        })
        
    timeline.sort(key=lambda x: x['date'], reverse=True)
    return jsonify({
        "vehicle": v.to_dict() if hasattr(v, 'to_dict') else v.id,
        "timeline": timeline
    }), 200
