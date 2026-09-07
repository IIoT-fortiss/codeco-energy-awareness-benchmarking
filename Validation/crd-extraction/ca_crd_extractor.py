# SPDX-FileCopyrightText: 2023 fortiss GmbH
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileContributor: Dalal Ali, fortiss

# generates the ca.csv file based on the CA CRD

import time
from datetime import datetime, timedelta
from kubernetes import client, config
import csv
import os

# Load k8s configuration
config.load_kube_config()

# Create API client instance
ca_client = client.CustomObjectsApi()

def fetch_crds():
    header_ls = ["time", "node_name", "greenness_cost", "resilience_cost"]
    csv_file_path = '/home/codeco/PDLC/Vaildation/Test_Workload/node_costs.csv'
    
    while True:
        # Track the start time
        start_time = datetime.now()
        
        while (datetime.now() - start_time) < timedelta(minutes=1):
            # Create and open a CSV file to store extracted data
            with open(csv_file_path, 'a', newline="\n") as f:
                writer = csv.writer(f)
                
                # Write the header if the file is empty
                if f.tell() == 0:
                    writer.writerow(header_ls)
                
                nodes = {}
                
                # Retrieve the CRD object
                ca_instance = ca_client.list_namespaced_custom_object(group='codeco.com', version='v1', namespace='default', plural='cas')
                
                for ca_obj in ca_instance["items"]:
                    nodes[ca_obj["spec"]["node_name"]] = {}
                    print(ca_obj)
                    
                    for spec in ca_obj["spec"]:
                        if spec == "node_name":
                            continue
                        nodes[ca_obj["spec"]["node_name"]][spec] = ca_obj["spec"][spec]
                
                timestamp = datetime.now().timestamp()
                time_obj = str(datetime.fromtimestamp(timestamp))
                
                data = []
                for node_name in nodes:
                    # Create the string to write to the file
                    data.append((time_obj, node_name, str(nodes[node_name]['greenness_cost']), str(nodes[node_name]['resilience_cost'])))
                
                # Write the extracted data fields to the CSV file
                for line in data:
                    writer.writerow(line)
                
            # Wait for 3 seconds before fetching again
            time.sleep(3)
        
        # Delete the CSV file after 5 minutes
        if os.path.exists(csv_file_path):
            os.remove(csv_file_path)

# Call the function to start the process
fetch_crds()
