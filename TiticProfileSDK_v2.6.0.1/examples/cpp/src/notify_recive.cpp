// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic

#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <atomic>


class NotifyReciveImp final : public titic::ISdkNotifyInterface {

public:
	
	/// \copydoc  titic::ISdkNotifyInterface::notify_all_available_device
	virtual void notify_all_available_device(const std::vector<std::pair<std::string, std::string>>& all_device) override;


	/// \copydoc titic::ISdkNotifyInterface::notify_control_cmd_ret_info
	virtual void notify_control_cmd_ret_info(const titic::SContorlRetInfoPtr con_ret_info) override;
};


int main(int argc, char* argv[]) {
    using namespace titic;
    SdkNotifyClient::NotifyClientOptions opts;
	opts.server_address_ = "127.0.0.1";
	opts.server_port_ = 10063;
	opts.notify_config_opt_ = SdkNotifyClient::NotifyClientOptions::ENotifyConfigOpt::NOTIFY_CONTROL_CMD_RET_INFO;
    opts.notify_cb_ = std::make_shared<NotifyReciveImp>();
    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
    if (argc == 3) {
        opts.server_port_ = static_cast<unsigned short>(std::atoi(argv[2]));
    }

    std::cout << "server ip address:\t" << opts.server_address_ << ":\t port:\t" << opts.server_port_ << std::endl;
    SdkNotifyClient client(opts);
    client.init_client();
    client.run_client();
    while (true){
        std::this_thread::sleep_for(std::chrono::seconds(10000));
    }
    client.unit_client();
    return 0;
}



void NotifyReciveImp::notify_all_available_device(const std::vector<std::pair<std::string, std::string>>& all_device) {
	
	(void)all_device;
    
}

void NotifyReciveImp::notify_control_cmd_ret_info(const titic::SContorlRetInfoPtr con_ret_info) {
  
	std::cout << "cmd guid:\t" << con_ret_info->control_cmd_guid_
			  << "\t error code:\t" << con_ret_info->error_code_
			  << std::endl;
}

