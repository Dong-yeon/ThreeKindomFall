class_name Toon
## 툰 재질(귀여움 실험): 불러온 모델의 모든 재질을 복사해 diffuse · specular를 Toon으로, 가장자리 빛(rim)을 켬.
## 원래 재질(glb에서 온 것)은 건드리지 않고 표면마다 덮어쓰기 재질로 씌움.

static func apply(node: Node, rim := 0.4) -> int:   # 바꾼 재질 수를 돌려줌(적용 확인용)
	var n := 0
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			if src is StandardMaterial3D:
				var m := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
				m.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
				m.specular_mode = BaseMaterial3D.SPECULAR_TOON
				m.rim_enabled = true
				m.rim = rim
				if mi.mesh.surface_get_format(i) & Mesh.ARRAY_FORMAT_COLOR:   # 정점 색으로 칠한 모델(D-356 찰흙 + 설정화 투사)
					m.vertex_color_use_as_albedo = true
				mi.set_surface_override_material(i, m)
				n += 1
	for c in node.get_children():
		n += apply(c, rim)
	return n
