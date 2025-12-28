SET(CMAKE_CSharp_FLAGS "/platform:x64")

macro(titic_profilometer_sdk_c_sharp_example target)
    # 设置支持的构建类型
    set(CMAKE_CONFIGURATION_TYPES "Debug;Release" CACHE STRING "Configurations" FORCE)

    add_executable(${target} ${target}.cs)

    # 设置程序集引用
    set_target_properties(${target} PROPERTIES
        VS_DOTNET_REFERENCES
            "System;System.Core"
		RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>"
		DEBUG_POSTFIX -d
		VS_DOTNET_TARGET_FRAMEWORK_VERSION "v4.8"
    )
	
	TARGET_LINK_OPTIONS(${target} PUBLIC /DEBUG /ASSEMBLYDEBUG)

    if (MSVC)
        set_target_properties(${target} PROPERTIES VS_DEBUGGER_WORKING_DIRECTORY "${CMAKE_INSTALL_PREFIX}/bin")   
    endif() 
endmacro(titic_profilometer_sdk_c_sharp_example)

titic_profilometer_sdk_c_sharp_example(get_version)
titic_profilometer_sdk_c_sharp_example(multiple_client_thread)
titic_profilometer_sdk_c_sharp_example(frame_recive)
titic_profilometer_sdk_c_sharp_example(switch_job_control)
titic_profilometer_sdk_c_sharp_example(scan_state_control)
titic_profilometer_sdk_c_sharp_example(frame_period_control_frame_recive)
titic_profilometer_sdk_c_sharp_example(point_cloud_length_control)
titic_profilometer_sdk_c_sharp_example(ext_trigger_control)
titic_profilometer_sdk_c_sharp_example(scan_mode_control)
titic_profilometer_sdk_c_sharp_example(scan_fps_control)
titic_profilometer_sdk_c_sharp_example(trigger_source_control)
titic_profilometer_sdk_c_sharp_example(get_connect_state)
titic_profilometer_sdk_c_sharp_example(reconnect_to_server)
titic_profilometer_sdk_c_sharp_example(soft_trigger_control)
titic_profilometer_sdk_c_sharp_example(reboot_sensor_control)
titic_profilometer_sdk_c_sharp_example(camera_exposure_control)
titic_profilometer_sdk_c_sharp_example(laser_state_control)
titic_profilometer_sdk_c_sharp_example(io_level_signal_trigger)
titic_profilometer_sdk_c_sharp_example(scan_roi_control)